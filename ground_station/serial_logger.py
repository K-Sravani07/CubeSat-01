
import serial
from pathlib import Path
from datetime import datetime

PORT = "COM7"
BAUD_RATE = 115200

log_dir = Path("data/experiments")
log_dir.mkdir(parents=True, exist_ok=True)

filename = log_dir / (
    "esp32_" +
    datetime.now().strftime("%Y%m%d_%H%M%S") +
    ".log"
)

print(f"Recording ESP32 output to: {filename}")
print("Press Ctrl+C to stop recording.")

try:
    with serial.Serial(
        PORT,
        BAUD_RATE,
        timeout=1
    ) as esp32, filename.open(
        "w", encoding="utf-8"
    ) as log:

        while True:
            line = esp32.readline().decode(
                "utf-8", errors="replace"
            ).strip()

            if line:
                timestamp = datetime.now().isoformat(
                    timespec="milliseconds"
                )

                record = f"{timestamp} | {line}"

                print(record, flush=True)
                log.write(record + "\n")
                log.flush()

except KeyboardInterrupt:
    print("\nRecording stopped.")

except serial.SerialException as error:
    print(f"Serial connection error: {error}")
