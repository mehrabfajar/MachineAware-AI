"""Pure presentation helpers for the Streamlit interface."""

from __future__ import annotations

import json
from typing import Any, Iterable


STATE_FIELDS = (
    ("machine_id", "Machine ID"), ("machine_mode", "Operating mode"),
    ("running", "Running"), ("active_alarm", "Active alarm"),
    ("safety_door_closed", "Safety door closed"), ("emergency_stop", "Emergency stop"),
    ("sensor_S12", "S12 guard latch"), ("sensor_S08", "S08 material sensor"),
    ("axis_x_ready", "X axis ready"), ("axis_y_ready", "Y axis ready"),
    ("drive_ready", "Drive ready"), ("network_status", "Network status"),
    ("material_present", "Material present"), ("current_job", "Current job"),
    ("job_validated", "Job validated"), ("safety_reset_required", "Safety reset required"),
    ("cycle_time", "Cycle time"),
)


def display_value(key: str, value: Any) -> str:
    if value is None:
        return "None"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if key == "cycle_time" and isinstance(value, (int, float)):
        return f"{value:.1f} s"
    return str(value)


def state_severity(key: str, value: Any, state: dict[str, Any]) -> str:
    """Classify a displayed value as normal, warning, neutral, or informational."""
    if key == "active_alarm": return "normal" if value in (None, "") else "warning"
    if key == "emergency_stop": return "warning" if value else "normal"
    if key == "safety_reset_required": return "warning" if value else "normal"
    if key == "network_status": return "normal" if value == "OK" else "warning"
    if key in {"safety_door_closed", "axis_x_ready", "axis_y_ready", "drive_ready", "job_validated"}: return "normal" if value else "warning"
    if key in {"sensor_S12", "sensor_S08"}:
        return "warning" if state.get("active_alarm") and not value else "normal"
    if key == "running": return "normal" if value else "neutral"
    return "info"


def filter_incidents(incidents: Iterable[dict[str, Any]], alarm: str = "All", search: str = "") -> list[dict[str, Any]]:
    query = search.strip().lower()
    matches = []
    for item in incidents:
        if alarm != "All" and item.get("alarm_code") != alarm:
            continue
        searchable = " ".join(str(item.get(key, "")) for key in ("incident_id", "alarm_code", "symptoms", "confirmed_root_cause", "action_taken", "outcome", "operator_notes")).lower()
        if query and query not in searchable:
            continue
        matches.append(item)
    return matches


def state_rows(state: dict[str, Any]) -> list[dict[str, str]]:
    return [{"key": key, "label": label, "value": display_value(key, state.get(key)), "severity": state_severity(key, state.get(key), state)} for key, label in STATE_FIELDS]


def compact_state_json(state: dict[str, Any]) -> str:
    return json.dumps(state, indent=2, sort_keys=True)

