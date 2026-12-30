
import json
import socket
import random
import time
from datetime import datetime, timezone


class Satellite:
    def __init__(self):
        self.packet_number = 0
        self.battery = 85.0

    def generate_telemetry(self):
        self.packet_number += 1

        # Simulate internal temperature
        temperature = round(random.uniform(25.0, 35.0), 2)

        # Simulate gradual battery discharge
        self.battery = max(
            0.0,
            self.battery - 0.05
        )

        # Simplified simulated battery voltage
        voltage = round(
            3.0 + (self.battery / 100.0) * 1.2,
            2
        )

        # Determine satellite health
        if self.battery < 20:
            status = "CRITICAL"
        elif self.battery < 40:
            status = "WARNING"
        else:
            status = "NORMAL"

        packet = {
            "satellite_id": "CUBESAT-01",
            "packet_id": self.packet_number,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "temperature_c": temperature,
            "battery_percent": round(
                self.battery, 2
            ),
            "voltage_v": voltage,
            "status": status
        }

        return packet



def main():
    satellite = Satellite()

    host = "127.0.0.1"
    port = 5000

    print("CUBESAT-01 TELEMETRY TRANSMITTER")
    print(f"Connecting to ground station at {host}:{port}")

    try:
        with socket.create_connection((host, port), timeout=5) as connection:
            print("[CONNECTED] Ground station online.\n")

            while True:
                packet = satellite.generate_telemetry()

                message = json.dumps(packet) + "\n"

                connection.sendall(message.encode("utf-8"))

                print(
                    f"[SENT] Packet #{packet['packet_id']} | "
                    f"Battery: {packet['battery_percent']}% | "
                    f"Status: {packet['status']}"
                )

                time.sleep(1)

    except ConnectionRefusedError:
        print("[ERROR] Ground station is not running.")

    except (TimeoutError, OSError) as error:
        print(f"[CONNECTION ERROR] {error}")

    except KeyboardInterrupt:
        print("\nSatellite transmitter stopped.")
if __name__ == "__main__":
    main()
