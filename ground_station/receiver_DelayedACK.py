import asyncio
import csv
import hashlib
import json
import socket
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from validation import validate_envelope

HOST = '0.0.0.0'
PORT = 5000
WS_HOST = '127.0.0.1'
WS_PORT = 8765

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / 'data'
DATA.mkdir(parents=True, exist_ok=True)
LOG = DATA / 'telemetry_v2.csv'

FIELDS = [
    'session_id', 'priority', 'satellite_id', 'packet_id',
    'timestamp', 'temperature_c', 'battery_percent',
    'voltage_v', 'status', 'received_at', 'payload_hash'
]

accepted = {}
# Experiment only: delay one ACK for the first newly stored packet.
ACK_DELAY_SECONDS = 8.0
fault_used = False
fault_target = None
latest = None
clients = set()
ws_loop = None


def load_history():
    if not LOG.exists():
        return
    with LOG.open('r', newline='', encoding='utf-8') as file:
        for row in csv.DictReader(file):
            key = (row['session_id'], int(row['packet_id']))
            accepted[key] = row['payload_hash']


def store(packet, session_id, priority, digest):
    row = dict(packet)
    row['session_id'] = session_id
    row['priority'] = priority
    row['payload_hash'] = digest
    row['received_at'] = datetime.now(timezone.utc).isoformat()
    new_file = not LOG.exists() or LOG.stat().st_size == 0
    with LOG.open('a', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)
        file.flush()
    return row


async def broadcast(row):
    if not clients:
        return
    message = json.dumps(row, separators=(',', ':'))
    for client in tuple(clients):
        try:
            await client.send(message)
        except Exception:
            clients.discard(client)


def publish(row):
    global latest
    latest = row
    if ws_loop is not None and ws_loop.is_running():
        asyncio.run_coroutine_threadsafe(broadcast(row), ws_loop)


def handle_message(message):
    if not isinstance(message, dict):
        raise ValueError('Message must be an object')
    if set(message) != {'session_id', 'priority', 'envelope'}:
        raise ValueError('Invalid message structure')

    session_id = message['session_id']
    priority = message['priority']
    if (
        not isinstance(session_id, str)
        or len(session_id) != 8
        or any(c not in '0123456789ABCDEF' for c in session_id)
    ):
        raise ValueError('Invalid session ID')
    if priority not in ('NORMAL', 'CRITICAL'):
        raise ValueError('Invalid priority')

    envelope = message['envelope']
    packet = validate_envelope(envelope)
    key = (session_id, packet['packet_id'])
    digest = hashlib.sha256(
        envelope['telemetry_json'].encode('utf-8')
    ).hexdigest()

    if key in accepted:
        if accepted[key] != digest:
            raise ValueError('Conflicting payload for existing ID')
        print(f'[DUPLICATE] Packet {key}', flush=True)
    else:
        row = store(packet, session_id, priority, digest)
        accepted[key] = digest
        publish(row)
        print(
            f"[STORED] Session {session_id} | Packet #{packet['packet_id']} | {priority}",
            flush=True,
        )

    return {
        'type': 'ACK',
        'session_id': session_id,
        'packet_id': packet['packet_id'],
    }


def tcp_receiver():
    global fault_used, fault_target
    print('CUBESAT EXPERIMENT: ONE DELAYED ACK + LIVE WEBSOCKET', flush=True)
    print(f'TCP listening on {HOST}:{PORT}', flush=True)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, PORT))
        server.listen(1)
        server.settimeout(1)
        while True:
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue
            print(f'[CONNECTED] {addr}', flush=True)
            with conn:
                conn.settimeout(10)
                with conn.makefile('rb') as stream:
                    while True:
                        try:
                            line = stream.readline(4097)
                            if not line:
                                break
                            if len(line) > 4096:
                                print('[REJECTED] Oversized message', flush=True)
                                break
                            message = json.loads(line.decode('utf-8'))
                            # Snapshot identities before processing to distinguish a new packet.
                            prior_keys = set(accepted)
                            ack = handle_message(message)
                            identity = (ack['session_id'], ack['packet_id'])
                            if not fault_used and identity not in prior_keys:
                                fault_used = True
                                fault_target = identity
                                print(
                                    f'[FAULT INJECTED] Delaying ACK by {ACK_DELAY_SECONDS:.1f}s '
                                    f'for session {identity[0]} packet #{identity[1]}',
                                    flush=True,
                                )
                                time.sleep(ACK_DELAY_SECONDS)
                                print(
                                    f'[DELAY COMPLETE] Attempting late ACK for packet #{identity[1]}',
                                    flush=True,
                                )
                            elif identity == fault_target:
                                print(
                                    f'[FAULT RECOVERY] Retransmitted packet #{identity[1]} observed; '
                                    'sending ACK',
                                    flush=True,
                                )
                                fault_target = None
                            conn.sendall((json.dumps(ack) + '\n').encode('utf-8'))
                            if identity == fault_target:
                                print(f'[LATE ACK SENT] Packet #{identity[1]} (socket write succeeded; ESP32 receipt not yet verified)', flush=True)
                        except (ValueError, UnicodeDecodeError) as error:
                            print(f'[REJECTED] {error}', flush=True)
                            if 'message' in locals() and isinstance(message, dict):
                                envelope = message.get('envelope', {})
                                if isinstance(envelope, dict):
                                    print(
                                        '[DEBUG TELEMETRY]',
                                        envelope.get('telemetry_json', '<missing>'),
                                        flush=True
                                        )
                        except (OSError, TimeoutError) as error:
                            print(f'[LINK ERROR] {error}', flush=True)
                            break
            print('[DISCONNECTED]', flush=True)


async def ws_handler(websocket):
    clients.add(websocket)
    print(f'[DASHBOARD CONNECTED] {len(clients)} viewer(s)', flush=True)
    try:
        if latest is not None:
            await websocket.send(json.dumps(latest, separators=(',', ':')))
        async for _ in websocket:
            pass
    finally:
        clients.discard(websocket)
        print(f'[DASHBOARD DISCONNECTED] {len(clients)} viewer(s)', flush=True)


async def main():
    global ws_loop
    try:
        import websockets
    except ImportError as error:
        raise SystemExit(
            'Missing dependency. Install it with: '
            'E:\\CubeSat-01\\.venv\\Scripts\\python.exe -m pip install websockets'
        ) from error

    load_history()
    ws_loop = asyncio.get_running_loop()
    async with websockets.serve(ws_handler, WS_HOST, WS_PORT):
        print(f'Dashboard WebSocket listening on ws://{WS_HOST}:{WS_PORT}', flush=True)
        thread = threading.Thread(target=tcp_receiver, daemon=True)
        thread.start()
        while thread.is_alive():
            await asyncio.sleep(0.5)
        raise RuntimeError('TCP receiver stopped unexpectedly. Check port 5000.')


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print('\nGround station stopped.')
