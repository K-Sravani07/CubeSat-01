
import json
import pytest

from validation import (
    calculate_crc32,
    validate_envelope
)


def make_packet():
    return {
        "satellite_id": "CUBESAT-01",
        "packet_id": 1,
        "timestamp": "uptime_ms:1000",
        "temperature_c": 28.5,
        "battery_percent": 85.0,
        "voltage_v": 4.02,
        "status": "NORMAL"
    }


def make_envelope(packet):
    raw = json.dumps(packet, separators=(",", ":"))

    return {
        "telemetry_json": raw,
        "crc32": calculate_crc32(raw)
    }


def test_valid_packet():
    packet = make_packet()
    result = validate_envelope(make_envelope(packet))

    assert result == packet


def test_corrupted_packet():
    envelope = make_envelope(make_packet())

    envelope["telemetry_json"] = (
        envelope["telemetry_json"].replace(
            '"battery_percent":85.0',
            '"battery_percent":95.0'
        )
    )

    with pytest.raises(ValueError, match="CRC mismatch"):
        validate_envelope(envelope)


def test_impossible_battery():
    packet = make_packet()
    packet["battery_percent"] = 950

    with pytest.raises(ValueError, match="out of range"):
        validate_envelope(make_envelope(packet))


def test_inconsistent_status():
    packet = make_packet()
    packet["battery_percent"] = 15

    with pytest.raises(ValueError, match="inconsistency"):
        validate_envelope(make_envelope(packet))
