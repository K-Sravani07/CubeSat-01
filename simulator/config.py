"""Configuration defaults for the CubeSat telemetry simulator and WebSocket server."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SimulatorConfig:
    """Runtime settings for the 1 Hz telemetry simulator and WebSocket endpoint."""

    host: str = "127.0.0.1"
    port: int = 8765
    rate_hz: float = 1.0
    satellite_id: str = "CUBESAT-01"
    voltage_min_v: float = 0.0
    voltage_max_v: float = 5.0
    orbit_period_s: float = 90.0
    include_optional_subsystems: bool = True
    seed: int | None = None

    @property
    def ws_url(self) -> str:
        return f"ws://{self.host}:{self.port}"

    @property
    def interval_s(self) -> float:
        if self.rate_hz <= 0:
            raise ValueError("rate_hz must be positive")
        return 1.0 / self.rate_hz
