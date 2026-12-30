"""Simulated CubeSat physics/subsystem model producing schema-validated telemetry."""

from __future__ import annotations

import math
import random
from datetime import datetime, timezone
from typing import Any

from schema.validator import validate_packet

from .config import SimulatorConfig


class CubeSatSimulator:
    """Generates ~1 Hz simulated CubeSat telemetry within a 0-5 V bus range."""

    VALID_FAULTS = {"thermal_high", "low_battery", "comms_loss", "voltage_drop"}

    def __init__(self, config: SimulatorConfig | None = None) -> None:
        self.config = config or SimulatorConfig()
        self._rng = random.Random(self.config.seed)
        self._packet_id = 0
        self._elapsed_s = 0.0
        self._battery_percent = 82.0
        self._temperature_c = 21.5
        self._active_fault: str | None = None

    @property
    def packet_id(self) -> int:
        return self._packet_id

    @property
    def active_fault(self) -> str | None:
        return self._active_fault

    def inject_fault(self, fault_name: str) -> None:
        """Activate a named simulated fault scenario for testing warning/critical states."""
        if fault_name not in self.VALID_FAULTS:
            raise ValueError(f"Unknown fault {fault_name!r}; expected one of {sorted(self.VALID_FAULTS)}")
        self._active_fault = fault_name

    def clear_fault(self) -> None:
        """Clear any active fault scenario and return toward nominal orbital evolution."""
        self._active_fault = None

    def step(self, dt_s: float | None = None) -> dict[str, Any]:
        """Advance simulation by dt_s seconds, build, and validate one telemetry packet."""
        step_dt = self.config.interval_s if dt_s is None else float(dt_s)
        if step_dt <= 0:
            raise ValueError("dt_s must be positive")

        self._elapsed_s += step_dt
        orbit_phase_rad = 2.0 * math.pi * (self._elapsed_s / self.config.orbit_period_s)
        sun_factor = math.sin(orbit_phase_rad)
        illuminated = sun_factor > -0.15

        # Thermal evolution (bounded smooth orbital swing + optional thermal fault)
        target_temp_c = 22.0 + 14.0 * sun_factor
        if self._active_fault == "thermal_high":
            target_temp_c = 66.0
        self._temperature_c += (target_temp_c - self._temperature_c) * min(1.0, 0.25 * step_dt)
        self._temperature_c += self._rng.uniform(-0.15, 0.15)
        self._temperature_c = max(-100.0, min(150.0, self._temperature_c))

        # Battery state-of-charge evolution
        if self._active_fault == "low_battery":
            charge_rate_per_s = -4.5
        elif self._active_fault == "voltage_drop":
            charge_rate_per_s = -1.5
        else:
            charge_rate_per_s = 0.35 if illuminated else -0.28
        self._battery_percent = max(5.0, min(98.0, self._battery_percent + charge_rate_per_s * step_dt))

        # Bus voltage mapped cleanly to 0-5 V initial simulator range
        base_v = 3.10 + (self._battery_percent / 100.0) * 1.15
        solar_boost_v = 0.25 * max(0.0, sun_factor) if illuminated else 0.0
        voltage_v = base_v + solar_boost_v + self._rng.uniform(-0.015, 0.015)
        if self._active_fault == "voltage_drop":
            voltage_v = 2.85 + self._rng.uniform(-0.03, 0.03)
        voltage_v = max(self.config.voltage_min_v, min(self.config.voltage_max_v, voltage_v))

        # Optional simulated RF comms & solar state
        link_up = self._active_fault != "comms_loss"
        rssi_dbm = -88.0 - 10.0 * (1.0 - max(0.0, sun_factor)) + self._rng.uniform(-1.5, 1.5)
        snr_db = 14.0 + 3.0 * sun_factor + self._rng.uniform(-0.6, 0.6)
        if not link_up:
            rssi_dbm = -138.0
            snr_db = -12.0

        alerts = self._evaluate_alerts(
            temperature_c=self._temperature_c,
            battery_percent=self._battery_percent,
            voltage_v=voltage_v,
            link_up=link_up,
        )
        status = self._derive_status(alerts)

        packet: dict[str, Any] = {
            "schema_version": "1.0.0",
            "packet_id": self._packet_id,
            "satellite_id": self.config.satellite_id,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "temperature_c": round(self._temperature_c, 2),
            "battery_percent": round(self._battery_percent, 2),
            "voltage_v": round(voltage_v, 3),
            "status": status,
            "dashboard_state": "ONLINE",
            "simulated": True,
            "source": {
                "mode": "simulated",
                "label": "SIMULATED TELEMETRY",
                "rate_hz": round(self.config.rate_hz, 3),
                "timestamp_origin": "wall_clock",
            },
        }

        if self.config.include_optional_subsystems:
            roll_rate = 0.6
            pitch_rate = -0.35
            yaw_rate = 1.2
            packet["attitude"] = {
                "simulated": True,
                "roll_deg": round(18.0 * math.sin(0.25 * self._elapsed_s), 2),
                "pitch_deg": round(12.0 * math.cos(0.18 * self._elapsed_s), 2),
                "yaw_deg": round((self._elapsed_s * 6.0) % 360.0, 2),
                "angular_rate_dps": {
                    "x": roll_rate,
                    "y": pitch_rate,
                    "z": yaw_rate,
                },
            }
            solar_power_w = max(0.0, 3.2 * max(0.0, sun_factor)) if illuminated else 0.0
            panel_v = min(self.config.voltage_max_v, 4.65 * max(0.0, sun_factor)) if illuminated else 0.05
            solar_current_a = (solar_power_w / panel_v) if panel_v > 0.2 else 0.0
            packet["solar"] = {
                "simulated": True,
                "power_w": round(solar_power_w, 3),
                "current_a": round(solar_current_a, 3),
                "panel_voltage_v": round(panel_v, 3),
                "illuminated": illuminated,
            }
            packet["comms"] = {
                "simulated": True,
                "link_up": link_up,
                "rssi_dbm": round(rssi_dbm, 2),
                "snr_db": round(snr_db, 2),
                "bitrate_bps": 9600 if link_up else 0,
            }

        if alerts:
            packet["alerts"] = alerts

        packet["extensions"] = {
            "orbit_phase": "sunlit" if illuminated else "eclipse",
            "active_fault": self._active_fault,
        }

        validate_packet(packet)
        self._packet_id += 1
        return packet

    @staticmethod
    def _evaluate_alerts(
        *,
        temperature_c: float,
        battery_percent: float,
        voltage_v: float,
        link_up: bool,
    ) -> list[dict[str, str]]:
        alerts: list[dict[str, str]] = []

        if temperature_c >= 60.0:
            alerts.append(
                {
                    "code": "THERMAL_OVERHEAT",
                    "severity": "CRITICAL",
                    "message": f"Temperature {temperature_c:.1f} C exceeds critical 60.0 C limit",
                    "field": "temperature_c",
                }
            )
        elif temperature_c >= 45.0:
            alerts.append(
                {
                    "code": "THERMAL_HIGH",
                    "severity": "WARNING",
                    "message": f"Temperature {temperature_c:.1f} C exceeds 45.0 C warning threshold",
                    "field": "temperature_c",
                }
            )
        elif temperature_c <= -20.0:
            alerts.append(
                {
                    "code": "THERMAL_FREEZE",
                    "severity": "CRITICAL",
                    "message": f"Temperature {temperature_c:.1f} C below -20.0 C critical limit",
                    "field": "temperature_c",
                }
            )

        if battery_percent < 20.0:
            alerts.append(
                {
                    "code": "EPS_BATTERY_CRITICAL",
                    "severity": "CRITICAL",
                    "message": f"Battery SoC {battery_percent:.1f}% below 20% critical threshold",
                    "field": "battery_percent",
                }
            )
        elif battery_percent < 35.0:
            alerts.append(
                {
                    "code": "EPS_BATTERY_LOW",
                    "severity": "WARNING",
                    "message": f"Battery SoC {battery_percent:.1f}% below 35% warning threshold",
                    "field": "battery_percent",
                }
            )

        if voltage_v < 3.15:
            alerts.append(
                {
                    "code": "EPS_BUS_UNDERVOLTAGE",
                    "severity": "CRITICAL",
                    "message": f"Bus voltage {voltage_v:.2f} V below 3.15 V critical limit",
                    "field": "voltage_v",
                }
            )
        elif voltage_v < 3.40:
            alerts.append(
                {
                    "code": "EPS_BUS_LOW",
                    "severity": "WARNING",
                    "message": f"Bus voltage {voltage_v:.2f} V below 3.40 V warning threshold",
                    "field": "voltage_v",
                }
            )

        if not link_up:
            alerts.append(
                {
                    "code": "RF_LINK_LOST",
                    "severity": "WARNING",
                    "message": "Simulated RF downlink lost",
                    "field": "comms",
                }
            )

        return alerts

    @staticmethod
    def _derive_status(alerts: list[dict[str, str]]) -> str:
        severities = {alert["severity"] for alert in alerts}
        if "CRITICAL" in severities:
            return "CRITICAL"
        if "WARNING" in severities:
            return "WARNING"
        return "NORMAL"
