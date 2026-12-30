"""Reusable validator for the CubeSat telemetry JSON contract."""

from __future__ import annotations

import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_PATH = Path(__file__).resolve().parent / "telemetry.schema.json"


@lru_cache(maxsize=1)
def load_schema() -> dict[str, Any]:
    """Load and check the telemetry JSON Schema once per process."""
    with SCHEMA_PATH.open("r", encoding="utf-8") as handle:
        schema = json.load(handle)
    Draft202012Validator.check_schema(schema)
    return schema


@lru_cache(maxsize=1)
def _get_validator() -> Draft202012Validator:
    format_checker = FormatChecker()

    @format_checker.checks("date-time", ValueError)
    def _check_iso_datetime(value: object) -> bool:
        if not isinstance(value, str):
            return True
        normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
        dt = datetime.fromisoformat(normalized)
        return dt.tzinfo is not None

    return Draft202012Validator(load_schema(), format_checker=format_checker)


def validate_packet(packet: dict[str, Any]) -> None:
    """Validate a telemetry packet dict against the JSON contract.

    Raises:
        jsonschema.ValidationError: When schema constraints or date-time format fail.
    """
    _get_validator().validate(packet)


def is_valid_packet(packet: dict[str, Any]) -> tuple[bool, str | None]:
    """Return (True, None) if valid, else (False, error_message)."""
    errors = sorted(_get_validator().iter_errors(packet), key=lambda err: list(err.path))
    if not errors:
        return True, None
    first = errors[0]
    path = ".".join(str(part) for part in first.path) or "<root>"
    return False, f"{path}: {first.message}"
