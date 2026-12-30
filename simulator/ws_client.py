"""Simple WebSocket client that receives and schema-validates CubeSat telemetry packets."""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
from contextlib import suppress
from typing import Any
from urllib.parse import urlparse

from schema.validator import validate_packet

from ._rfc6455 import (
    OPCODE_CLOSE,
    OPCODE_PING,
    OPCODE_PONG,
    OPCODE_TEXT,
    WebSocketProtocolError,
    compute_accept_key,
    encode_frame,
    read_frame,
)


async def receive_and_validate(
    url: str = "ws://127.0.0.1:8765",
    *,
    count: int = 3,
    timeout_s: float = 10.0,
) -> list[dict[str, Any]]:
    """Connect to url, receive `count` telemetry packets, validate each, and disconnect cleanly."""
    parsed = urlparse(url)
    if parsed.scheme != "ws" or not parsed.hostname:
        raise ValueError(f"Unsupported WebSocket URL: {url!r}")

    host = parsed.hostname
    port = parsed.port or 80
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"

    reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout=timeout_s)
    packets: list[dict[str, Any]] = []

    try:
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        handshake = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            "\r\n"
        ).encode("ascii")
        writer.write(handshake)
        await writer.drain()

        raw_response = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=timeout_s)
        lines = raw_response.decode("latin-1").split("\r\n")
        if not lines or "101" not in lines[0]:
            raise WebSocketProtocolError(f"Handshake rejected: {lines[0] if lines else 'empty'}")

        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                name, value = line.split(":", 1)
                headers[name.strip().lower()] = value.strip()

        expected_accept = compute_accept_key(key)
        if headers.get("sec-websocket-accept") != expected_accept:
            raise WebSocketProtocolError("Invalid Sec-WebSocket-Accept header")

        while len(packets) < count:
            opcode, payload = await asyncio.wait_for(read_frame(reader), timeout=timeout_s)
            if opcode == OPCODE_PING:
                writer.write(encode_frame(OPCODE_PONG, payload, mask=True))
                await writer.drain()
                continue
            if opcode == OPCODE_CLOSE:
                break
            if opcode != OPCODE_TEXT:
                continue

            packet = json.loads(payload.decode("utf-8"))
            validate_packet(packet)
            packets.append(packet)

        with suppress(OSError):
            writer.write(encode_frame(OPCODE_CLOSE, b"", mask=True))
            await writer.drain()
    finally:
        if not writer.is_closing():
            writer.close()
        with suppress(OSError, asyncio.CancelledError):
            await writer.wait_closed()

    return packets


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Receive and validate CubeSat telemetry over WebSocket.")
    parser.add_argument("--url", default="ws://127.0.0.1:8765", help="WebSocket URL (default: ws://127.0.0.1:8765)")
    parser.add_argument("--count", type=int, default=3, help="Number of telemetry packets to validate (default: 3)")
    parser.add_argument("--timeout", type=float, default=10.0, help="Per-operation timeout in seconds (default: 10.0)")
    args = parser.parse_args(argv)

    packets = asyncio.run(receive_and_validate(args.url, count=args.count, timeout_s=args.timeout))
    for pkt in packets:
        print(
            f"[VALID] packet_id={pkt['packet_id']} status={pkt['status']} "
            f"temp={pkt['temperature_c']}C batt={pkt['battery_percent']}% "
            f"v={pkt['voltage_v']}V simulated={pkt['simulated']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
