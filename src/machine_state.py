"""Load and validate selected synthetic machine-state scenarios."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


REQUIRED_STATE_FIELDS = {"scenario_id", "description", "timestamp", "machine_id", "machine_mode", "running", "active_alarm", "safety_door_closed", "emergency_stop", "sensor_S12", "sensor_S08", "material_present", "axis_x_ready", "axis_y_ready", "drive_ready", "network_status", "current_job", "job_validated", "safety_reset_required"}


def load_machine_states(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Machine-state dataset not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("Machine-state dataset must be a JSON list")
    for item in payload:
        missing = REQUIRED_STATE_FIELDS - set(item)
        if missing:
            raise ValueError(f"State {item.get('scenario_id', '<unknown>')} is missing fields: {sorted(missing)}")
    return payload


def get_machine_state(states: list[dict[str, Any]], scenario_id: str) -> dict[str, Any]:
    for item in states:
        if item["scenario_id"] == scenario_id:
            return dict(item)
    raise KeyError(f"Unknown machine-state scenario: {scenario_id}")

