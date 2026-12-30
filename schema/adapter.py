"""Explicit adapter for converting CubeSat-style external packets into the canonical schema."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from .validator import validate_packet

_VALID_STATUSES = {"NORMAL", "WARNING", "CRITICAL"}


def _format_utc_iso(dt: datetime) -> str:
    utc_dt = dt.astimezone(timezone.utc)
    return utc_dt.isoformat().replace("+00:00", "Z")


def adapt_cubesat_packet(
    raw: dict[str, Any],
    *,
    satellite_id: str = "CUBESAT-01",
    simulated: bool = False,
    boot_epoch_utc: datetime | None = None,
    received_at_utc: datetime | None = None,
) -> dict[str, Any]:
    """Convert an external CubeSat-style telemetry packet into the canonical schema.

    Preserves original packet_id, status, temperature_c, battery_percent, and voltage_v.
    Converts uptime-based timestamps explicitly using either boot_epoch_utc or
    received_at_utc without inventing onboard measurement times.
    """
    packet_id = raw.get("packet_id", raw.get("id"))
    if packet_id is None:
        raise ValueError("Missing packet_id/id in raw CubeSat packet")

    raw_status = str(raw.get("status", raw.get("state", ""))).upper()
    if raw_status not in _VALID_STATUSES:
        raise ValueError(f"Unsupported status value: {raw_status!r}")

    temperature_c = raw.get("temperature_c", raw.get("temp_c"))
    battery_percent = raw.get("battery_percent", raw.get("batt_pct", raw.get("battery_pct")))
    voltage_v = raw.get("voltage_v", raw.get("vbus_v", raw.get("voltage")))
    if temperature_c is None or battery_percent is None or voltage_v is None:
        raise ValueError("Missing required measurement fields (temperature, battery, voltage)")

    extensions: dict[str, Any] = {}
    timestamp_origin = "wall_clock"

    if "timestamp" in raw and isinstance(raw["timestamp"], str):
        timestamp_iso = raw["timestamp"]
    elif "uptime_ms" in raw or "uptime_s" in raw:
        uptime_s = float(raw["uptime_s"]) if "uptime_s" in raw else float(raw["uptime_ms"]) / 1000.0
        if "uptime_ms" in raw:
            extensions["uptime_ms"] = raw["uptime_ms"]
        if "uptime_s" in raw:
            extensions["uptime_s"] = raw["uptime_s"]

        if boot_epoch_utc is not None:
            timestamp_iso = _format_utc_iso(boot_epoch_utc + timedelta(seconds=uptime_s))
            timestamp_origin = "uptime_converted"
        elif received_at_utc is not None:
            timestamp_iso = _format_utc_iso(received_at_utc)
            timestamp_origin = "ground_station_rx"
        else:
            raise ValueError(
                "Uptime-based packet requires boot_epoch_utc or received_at_utc to convert timestamp explicitly"
            )
    else:
        raise ValueError("Packet must include ISO 'timestamp' or 'uptime_ms'/'uptime_s'")

    canonical: dict[str, Any] = {
        "schema_version": "1.0.0",
        "packet_id": int(packet_id),
        "satellite_id": str(raw.get("satellite_id", satellite_id)),
        "timestamp": timestamp_iso,
        "temperature_c": float(temperature_c),
        "battery_percent": float(battery_percent),
        "voltage_v": float(voltage_v),
        "status": raw_status,
        "simulated": bool(raw.get("simulated", simulated)),
        "source": {
            "mode": "simulated" if bool(raw.get("simulated", simulated)) else "hardware",
            "label": "SIMULATED TELEMETRY" if bool(raw.get("simulated", simulated)) else "EXTERNAL TELEMETRY",
            "timestamp_origin": timestamp_origin,
        },
    }

    if extensions:
        canonical["extensions"] = extensions

    validate_packet(canonical)
    return canonical
