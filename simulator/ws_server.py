"""Local 1 Hz WebSocket telemetry server broadcasting schema-validated CubeSat JSON."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import signal
from contextlib import suppress
from typing import Any

from schema.validator import validate_packet

from ._rfc6455 import (
    OPCODE_CLOSE,
    OPCODE_PING,
    OPCODE_PONG,
    OPCODE_TEXT,
    WebSocketClosed,
    WebSocketProtocolError,
    compute_accept_key,
    encode_frame,
    read_frame,
)
from .config import SimulatorConfig
from .models import CubeSatSimulator

LOGGER = logging.getLogger("cubesat.ws_server")


class TelemetryWebSocketServer:
    """Asyncio RFC 6455 WebSocket server streaming ~1 Hz simulated CubeSat telemetry."""

    def __init__(
        self,
        config: SimulatorConfig | None = None,
        simulator: CubeSatSimulator | None = None,
    ) -> None:
        self.config = config or SimulatorConfig()
        self.simulator = simulator or CubeSatSimulator(self.config)
        self._server: asyncio.AbstractServer | None = None
        self._clients: set[asyncio.StreamWriter] = set()
        self._client_tasks: set[asyncio.Task[None]] = set()
        self._broadcast_task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()
        self._bound_port: int = self.config.port

    @property
    def port(self) -> int:
        return self._bound_port

    @property
    def url(self) -> str:
        return f"ws://{self.config.host}:{self._bound_port}"

    @property
    def client_count(self) -> int:
        return len(self._clients)

    @property
    def is_running(self) -> bool:
        return self._server is not None and self._server.is_serving()

    async def __aenter__(self) -> TelemetryWebSocketServer:
        await self.start()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.stop()

    async def start(self) -> None:
        """Bind the TCP socket, accept WebSocket clients, and begin 1 Hz broadcasts."""
        if self._server is not None:
            return
        self._stop_event.clear()
        self._server = await asyncio.start_server(
            self._on_tcp_connect,
            host=self.config.host,
            port=self.config.port,
        )
        sockets = self._server.sockets or []
        if sockets:
            self._bound_port = int(sockets[0].getsockname()[1])
        self._broadcast_task = asyncio.create_task(self._broadcast_loop(), name="telemetry-broadcast")
        LOGGER.info("Telemetry WebSocket server listening on %s at %.2f Hz", self.url, self.config.rate_hz)

    async def stop(self) -> None:
        """Gracefully close all clients, stop the broadcast loop, and close the server."""
        self._stop_event.set()

        if self._broadcast_task is not None:
            self._broadcast_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._broadcast_task
            self._broadcast_task = None

        for writer in list(self._clients):
            await self._safe_close_writer(writer, send_ws_close=True)
        self._clients.clear()

        for task in list(self._client_tasks):
            task.cancel()
        if self._client_tasks:
            await asyncio.gather(*self._client_tasks, return_exceptions=True)
        self._client_tasks.clear()

        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        LOGGER.info("Telemetry WebSocket server stopped cleanly")

    async def wait_stopped(self) -> None:
        await self._stop_event.wait()

    async def _on_tcp_connect(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        if task is not None:
            self._client_tasks.add(task)
            task.add_done_callback(self._client_tasks.discard)
        await self._handle_client(reader, writer)

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        try:
            upgraded = await self._perform_handshake(reader, writer)
            if not upgraded:
                await self._safe_close_writer(writer, send_ws_close=False)
                return

            self._clients.add(writer)
            LOGGER.info("Client connected: %s (total=%d)", peer, len(self._clients))

            while not self._stop_event.is_set():
                opcode, payload = await read_frame(reader)
                if opcode == OPCODE_CLOSE:
                    await self._safe_send_frame(writer, encode_frame(OPCODE_CLOSE, b""))
                    break
                if opcode == OPCODE_PING:
                    await self._safe_send_frame(writer, encode_frame(OPCODE_PONG, payload))
                elif opcode == OPCODE_TEXT:
                    await self._handle_client_message(writer, payload)
        except (WebSocketClosed, WebSocketProtocolError, ConnectionResetError, BrokenPipeError, OSError):
            LOGGER.debug("Client disconnected: %s", peer)
        except asyncio.CancelledError:
            raise
        except Exception:
            LOGGER.exception("Unexpected error in client handler for %s", peer)
        finally:
            self._clients.discard(writer)
            await self._safe_close_writer(writer, send_ws_close=False)
            LOGGER.debug("Client cleaned up: %s (total=%d)", peer, len(self._clients))

    async def _perform_handshake(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> bool:
        try:
            raw_head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=5.0)
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, OSError):
            return False

        lines = raw_head.decode("latin-1", errors="ignore").split("\r\n")
        if not lines or not lines[0].startswith("GET "):
            writer.write(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
            await writer.drain()
            return False

        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                name, value = line.split(":", 1)
                headers[name.strip().lower()] = value.strip()

        ws_key = headers.get("sec-websocket-key")
        upgrade = headers.get("upgrade", "").lower()
        if not ws_key or upgrade != "websocket":
            writer.write(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
            await writer.drain()
            return False

        accept = compute_accept_key(ws_key)
        response = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n"
            "\r\n"
        ).encode("ascii")
        writer.write(response)
        await writer.drain()
        return True

    async def _handle_client_message(self, writer: asyncio.StreamWriter, payload: bytes) -> None:
        """Handle optional control commands without disrupting telemetry broadcasting."""
        try:
            msg = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if not isinstance(msg, dict):
            return

        command = msg.get("command")
        reply: dict[str, Any] | None = None
        if command == "inject_fault":
            fault = str(msg.get("fault", ""))
            try:
                self.simulator.inject_fault(fault)
                reply = {"type": "ack", "command": "inject_fault", "fault": fault, "ok": True}
            except ValueError as exc:
                reply = {"type": "ack", "command": "inject_fault", "ok": False, "error": str(exc)}
        elif command == "clear_fault":
            self.simulator.clear_fault()
            reply = {"type": "ack", "command": "clear_fault", "ok": True}
        elif command == "ping":
            reply = {"type": "pong"}

        if reply is not None:
            frame = encode_frame(OPCODE_TEXT, json.dumps(reply, separators=(",", ":")).encode("utf-8"))
            await self._safe_send_frame(writer, frame)

    async def _broadcast_loop(self) -> None:
        loop = asyncio.get_running_loop()
        interval = self.config.interval_s
        next_tick = loop.time()

        while not self._stop_event.is_set():
            packet = self.simulator.step(dt_s=interval)
            validate_packet(packet)
            encoded = json.dumps(packet, separators=(",", ":")).encode("utf-8")
            frame = encode_frame(OPCODE_TEXT, encoded)

            if self._clients:
                await self._broadcast_frame(frame)

            next_tick += interval
            delay = max(0.0, next_tick - loop.time())
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=delay)
            except asyncio.TimeoutError:
                continue

    async def _broadcast_frame(self, frame: bytes) -> None:
        dead_clients: list[asyncio.StreamWriter] = []
        for writer in list(self._clients):
            ok = await self._safe_send_frame(writer, frame)
            if not ok:
                dead_clients.append(writer)
        for writer in dead_clients:
            self._clients.discard(writer)
            await self._safe_close_writer(writer, send_ws_close=False)

    @staticmethod
    async def _safe_send_frame(writer: asyncio.StreamWriter, frame: bytes) -> bool:
        if writer.is_closing():
            return False
        try:
            writer.write(frame)
            await asyncio.wait_for(writer.drain(), timeout=2.0)
            return True
        except (ConnectionResetError, BrokenPipeError, asyncio.TimeoutError, OSError):
            return False

    @staticmethod
    async def _safe_close_writer(writer: asyncio.StreamWriter, *, send_ws_close: bool) -> None:
        if send_ws_close and not writer.is_closing():
            with suppress(ConnectionResetError, BrokenPipeError, OSError, asyncio.TimeoutError):
                writer.write(encode_frame(OPCODE_CLOSE, b""))
                await asyncio.wait_for(writer.drain(), timeout=0.5)
        if not writer.is_closing():
            writer.close()
        with suppress(ConnectionResetError, BrokenPipeError, OSError, asyncio.CancelledError):
            await writer.wait_closed()


async def _run_server_cli(config: SimulatorConfig) -> None:
    server = TelemetryWebSocketServer(config=config)
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(server.stop()))

    await server.start()
    try:
        await server.wait_stopped()
    finally:
        await server.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the 1 Hz CubeSat simulated telemetry WebSocket server.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    parser.add_argument("--rate", type=float, default=1.0, help="Telemetry broadcast rate in Hz (default: 1.0)")
    parser.add_argument("--satellite-id", default="CUBESAT-01", help="Satellite identifier (default: CUBESAT-01)")
    parser.add_argument("--minimal", action="store_true", help="Emit only core telemetry fields without optional blocks")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args(argv)

    logging.basicConfig(level=getattr(logging, args.log_level), format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    config = SimulatorConfig(
        host=args.host,
        port=args.port,
        rate_hz=args.rate,
        satellite_id=args.satellite_id,
        include_optional_subsystems=not args.minimal,
    )
    try:
        asyncio.run(_run_server_cli(config))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
