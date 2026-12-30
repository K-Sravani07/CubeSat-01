
import json
import socket

from validation import calculate_crc32


def make_message(packet_id):
    packet = {
        "satellite_id": "CUBESAT-01",
        "packet_id": packet_id,
        "timestamp": "uptime_ms:1000",
        "temperature_c": 28.5,
        "battery_percent": 85.0,
        "voltage_v": 4.02,
        "status": "NORMAL"
    }

    raw = json.dumps(
        packet, separators=(",", ":")
    )

    return {
        "session_id": "A82F19C4",
        "priority": "CRITICAL" if packet_id == 3
                    else "NORMAL",
        "envelope": {
            "telemetry_json": raw,
            "crc32": calculate_crc32(raw)
        }
    }


with socket.create_connection(
    ("127.0.0.1", 5000), timeout=5
) as connection:

    connection.settimeout(5)

    with connection.makefile("rb") as stream:
        for packet_id in [3, 1, 2, 3]:
            message = make_message(packet_id)

            connection.sendall(
                (json.dumps(message) + "\n")
                .encode("utf-8")
            )

            response = json.loads(
                stream.readline().decode("utf-8")
            )

            assert response["type"] == "ACK"
            assert response["packet_id"] == packet_id
            assert response["session_id"] == "A82F19C4"

            print(
                f"Packet {packet_id}: ACK received"
            )
