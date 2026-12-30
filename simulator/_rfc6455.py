"""Minimal RFC 6455 WebSocket framing and handshake helpers using Python stdlib."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import struct

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

OPCODE_CONT = 0x0
OPCODE_TEXT = 0x1
OPCODE_BINARY = 0x2
OPCODE_CLOSE = 0x8
OPCODE_PING = 0x9
OPCODE_PONG = 0xA


class WebSocketClosed(Exception):
    """Raised when the peer closes the WebSocket connection."""


class WebSocketProtocolError(Exception):
    """Raised when a malformed WebSocket frame or handshake is encountered."""


def compute_accept_key(client_key: str) -> str:
    """Compute the RFC 6455 Sec-WebSocket-Accept header value."""
    digest = hashlib.sha1((client_key.strip() + WS_GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


def encode_frame(opcode: int, payload: bytes = b"", *, mask: bool = False) -> bytes:
    """Encode a single FIN=1 RFC 6455 WebSocket frame."""
    header = bytearray()
    header.append(0x80 | (opcode & 0x0F))

    length = len(payload)
    mask_bit = 0x80 if mask else 0x00

    if length < 126:
        header.append(mask_bit | length)
    elif length <= 0xFFFF:
        header.append(mask_bit | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(mask_bit | 127)
        header.extend(struct.pack("!Q", length))

    if not mask:
        return bytes(header) + payload

    mask_key = os.urandom(4)
    header.extend(mask_key)
    masked_payload = bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload))
    return bytes(header) + masked_payload


async def read_frame(reader: asyncio.StreamReader, *, max_payload_bytes: int = 1024 * 1024) -> tuple[int, bytes]:
    """Read a complete WebSocket message (reassembling fragmented frames)."""
    message_opcode: int | None = None
    chunks: list[bytes] = []

    while True:
        try:
            first_two = await reader.readexactly(2)
        except asyncio.IncompleteReadError as exc:
            raise WebSocketClosed("Stream closed while reading frame header") from exc

        b1, b2 = first_two[0], first_two[1]
        fin = bool(b1 & 0x80)
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        length = b2 & 0x7F

        if length == 126:
            try:
                (length,) = struct.unpack("!H", await reader.readexactly(2))
            except asyncio.IncompleteReadError as exc:
                raise WebSocketClosed("Stream closed while reading 16-bit length") from exc
        elif length == 127:
            try:
                (length,) = struct.unpack("!Q", await reader.readexactly(8))
            except asyncio.IncompleteReadError as exc:
                raise WebSocketClosed("Stream closed while reading 64-bit length") from exc

        if length > max_payload_bytes:
            raise WebSocketProtocolError(f"Payload too large: {length} bytes")

        mask_key = b""
        if masked:
            try:
                mask_key = await reader.readexactly(4)
            except asyncio.IncompleteReadError as exc:
                raise WebSocketClosed("Stream closed while reading mask key") from exc

        try:
            payload = await reader.readexactly(length) if length > 0 else b""
        except asyncio.IncompleteReadError as exc:
            raise WebSocketClosed("Stream closed while reading payload") from exc

        if masked and payload:
            payload = bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload))

        # Control frames (opcode >= 0x8) must not be fragmented and can appear mid-stream.
        if opcode >= 0x8:
            return opcode, payload

        if message_opcode is None:
            if opcode == OPCODE_CONT:
                raise WebSocketProtocolError("Unexpected continuation frame")
            message_opcode = opcode
        elif opcode != OPCODE_CONT:
            raise WebSocketProtocolError("Expected continuation frame")

        chunks.append(payload)
        if fin:
            return message_opcode, b"".join(chunks)
