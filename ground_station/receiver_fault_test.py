
import csv
import json
import socket
import hashlib
from pathlib import Path
from datetime import datetime, timezone

from validation import validate_envelope

HOST = "0.0.0.0"
PORT = 5000

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)

LOG = DATA / "telemetry_v2.csv"

FIELDS = [
    "session_id",
    "priority",
    "satellite_id",
    "packet_id",
    "timestamp",
    "temperature_c",
    "battery_percent",
    "voltage_v",
    "status",
    "received_at",
    "payload_hash"
]

# Cache previously accepted packet identities.
accepted = {}


def load_history():
    if not LOG.exists():
        return

    with LOG.open(
        "r", newline="", encoding="utf-8"
    ) as file:
        for row in csv.DictReader(file):
            key = (
                row["session_id"],
                int(row["packet_id"])
            )
            accepted[key] = row["payload_hash"]


def store(packet, session_id, priority, digest):
    row = dict(packet)

    row["session_id"] = session_id
    row["priority"] = priority
    row["payload_hash"] = digest
    row["received_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    new_file = (
        not LOG.exists() or LOG.stat().st_size == 0
    )

    with LOG.open(
        "a", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=FIELDS
        )

        if new_file:
            writer.writeheader()

        writer.writerow(row)
        file.flush()


def handle_message(message):
    if not isinstance(message, dict):
        raise ValueError("Message must be an object")

    if set(message) != {
        "session_id", "priority", "envelope"
    }:
        raise ValueError("Invalid message structure")

    session_id = message["session_id"]
    priority = message["priority"]

    if (
        not isinstance(session_id, str)
        or len(session_id) != 8
        or any(c not in "0123456789ABCDEF"
               for c in session_id)
    ):
        raise ValueError("Invalid session ID")

    if priority not in ("NORMAL", "CRITICAL"):
        raise ValueError("Invalid priority")

    envelope = message["envelope"]

    packet = validate_envelope(envelope)

    key = (session_id, packet["packet_id"])

    digest = hashlib.sha256(
        envelope["telemetry_json"].encode("utf-8")
    ).hexdigest()

    if key in accepted:
        if accepted[key] != digest:
            raise ValueError(
                "Conflicting payload for existing ID"
            )

        print(f"[DUPLICATE] Packet {key}")
    else:
        store(packet, session_id, priority, digest)
        accepted[key] = digest

        print(
            f"[STORED] Session {session_id} | "
            f"Packet #{packet['packet_id']} | "
            f"{priority}"
        )

    return {
        "type": "ACK",
        "session_id": session_id,
        "packet_id": packet["packet_id"]
    }


def main():
    load_history()

    print("CUBESAT GROUND STATION V2")
    print(f"Listening on {HOST}:{PORT}")

    with socket.socket(
        socket.AF_INET, socket.SOCK_STREAM
    ) as server:

        server.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR, 1
        )

        server.bind((HOST, PORT))
        server.listen(1)
        server.settimeout(1)

        try:
            while True:
                try:
                    conn, addr = server.accept()
                except socket.timeout:
                    continue

                print(f"[CONNECTED] {addr}")

                with conn:
                    conn.settimeout(10)

                    with conn.makefile(
                        "rb"
                    ) as stream:
                        while True:
                            try:
                                line = stream.readline(4097)

                                if not line:
                                    break

                                if len(line) > 4096:
                                    print("[REJECTED] Oversized message")
                                    break

                                message = json.loads(
                                    line.decode("utf-8")
                                )

                                ack = handle_message(message)
                                if (
                                     ack["packet_id"] == 5
                                     
                                     and not getattr(main, "ack_dropped", False)
                                     ):
                                     main.ack_dropped = True
                                     print("[FAULT INJECTED] ACK for packet #5 suppressed")
                                     continue
                                conn.sendall(
                                    (json.dumps(ack) + "\n")
                                    .encode("utf-8")
                                    )

                            except (
                                ValueError,
                                UnicodeDecodeError
                            ) as error:
                                print(f"[REJECTED] {error}")

                            except (
                                OSError,
                                TimeoutError
                            ) as error:
                                print(f"[LINK ERROR] {error}")
                                break

                print("[DISCONNECTED]")

        except KeyboardInterrupt:
            print("\nGround station stopped.")


if __name__ == "__main__":
    main()
