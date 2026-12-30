
import json
import re
import zlib


REQUIRED_FIELDS = {
    "satellite_id",
    "packet_id",
    "timestamp",
    "temperature_c",
    "battery_percent",
    "voltage_v",
    "status"
}


def calculate_crc32(text):
    checksum = zlib.crc32(text.encode("utf-8"))
    return f"{checksum:08X}"


def validate_envelope(envelope):
    if not isinstance(envelope, dict):
        raise ValueError("Envelope must be an object")

    if set(envelope) != {"telemetry_json", "crc32"}:
        raise ValueError("Unexpected envelope fields")

    raw = envelope["telemetry_json"]
    received_crc = envelope["crc32"]

    if not isinstance(raw, str):
        raise ValueError("Telemetry payload must be a string")

    if not isinstance(received_crc, str) or not re.fullmatch(
        r"[0-9A-Fa-f]{8}", received_crc
    ):
        raise ValueError("Invalid CRC format")

    expected_crc = calculate_crc32(raw)

    if received_crc.upper() != expected_crc:
        raise ValueError("CRC mismatch")

    packet = json.loads(raw)
    validate_telemetry(packet)

    return packet


def validate_telemetry(packet):
    if not isinstance(packet, dict):
        raise ValueError("Telemetry must be an object")

    if set(packet) != REQUIRED_FIELDS:
        raise ValueError("Missing or unexpected telemetry fields")

    if packet["satellite_id"] != "CUBESAT-01":
        raise ValueError("Unknown satellite ID")

    packet_id = packet["packet_id"]

    if type(packet_id) is not int or packet_id < 1:
        raise ValueError("Invalid packet ID")

    if not isinstance(packet["timestamp"], str):
        raise ValueError("Invalid timestamp")

    if not re.fullmatch(
        r"uptime_ms:[0-9]+", packet["timestamp"]
    ):
        raise ValueError("Invalid uptime format")

    for field, minimum, maximum in [
        ("temperature_c", -40, 125),
        ("battery_percent", 0, 100),
        ("voltage_v", 0, 5)
    ]:
        value = packet[field]

        if type(value) not in (int, float):
            raise ValueError(f"Invalid type for {field}")

        if not minimum <= value <= maximum:
            raise ValueError(f"{field} out of range")

    battery = packet["battery_percent"]

    if battery < 20:
        expected_status = "CRITICAL"
    elif battery < 40:
        expected_status = "WARNING"
    else:
        expected_status = "NORMAL"

    if packet["status"] != expected_status:
        raise ValueError("Battery status inconsistency")
