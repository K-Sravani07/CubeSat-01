from validation import validate_envelope
import socket
import json
import csv
from pathlib import Path
from datetime import datetime, timezone


HOST = "0.0.0.0"
PORT = 5000

# Save telemetry in the project directory
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

CSV_FILE = DATA_DIR / "telemetry_log.csv"

FIELDS = [
    "satellite_id",
    "packet_id",
    "timestamp",
    "temperature_c",
    "battery_percent",
    "voltage_v",
    "status",
    "received_at"
]
last_packet_id = None


def save_packet(packet):
    file_exists = CSV_FILE.exists()

    with open(CSV_FILE, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)

        if not file_exists or CSV_FILE.stat().st_size == 0:
            writer.writeheader()

        writer.writerow(packet)



def process_packet(packet):
    global last_packet_id

    current_id = packet["packet_id"]

    if last_packet_id is not None:
        if current_id == last_packet_id:
            print(f"[DUPLICATE] Packet #{current_id}")
            return

        if current_id < last_packet_id:
            print(
                f"[OUT OF ORDER / RESET] "
                f"Packet #{current_id}"
            )
            return

        if current_id > last_packet_id + 1:
            missing = current_id - last_packet_id - 1

            print(
                f"[MISSING] {missing} packet(s) "
                f"before #{current_id}"
            )
    
    last_packet_id = current_id

    packet["received_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    save_packet(packet)

    print(
        f"[VALID] Packet #{current_id} | "
        f"Battery: {packet['battery_percent']}% | "
        f"Status: {packet['status']}"
    )
    return True


def main():
    print("CUBESAT-01 GROUND STATION")
    print(f"Listening on {HOST}:{PORT}")
    print("Press Ctrl+C to stop.\n")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR,
            1
        )

        server.bind((HOST, PORT))
        server.listen(1)
        server.settimeout(1.0)

        try:
            while True:
                try:
                    connection, address = server.accept()
                except socket.timeout:
                    continue

                print(f"[CONNECTED] {address}")

                with connection:
                    with connection.makefile(
                        "r", encoding="utf-8"
                    ) as stream:

                        
                        
                        for line in stream:
                            try:
                                envelope = json.loads(line)

                                packet = validate_envelope(
                                    envelope
                                )

                                accepted = process_packet(packet)

                                if accepted:
                                    ack = {
                                        "type": "ACK",
                                        "packet_id": packet["packet_id"]
                                    }

                                    response = (
                                        json.dumps(ack) + "\n"
                                    )

                                    connection.sendall(
                                        response.encode("utf-8")
                                    )

                            except (
                                json.JSONDecodeError,
                                ValueError
                            ) as error:
                                print(f"[REJECTED] {error}")

                            except OSError as error:
                                print(f"[CONNECTION ERROR] {error}")
                                break
                print("[DISCONNECTED] Satellite connection closed.")

        except KeyboardInterrupt:
            print("\nGround station stopped.")


if __name__ == "__main__":
    main()
