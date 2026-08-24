"""Cross-dataset validation for the synthetic MA-200 data."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANUAL = (ROOT / "data/manual/synthetic_machine_manual.md").read_text(encoding="utf-8")
STATES = json.loads((ROOT / "data/machine_states/scenarios.json").read_text(encoding="utf-8"))
INCIDENTS = json.loads((ROOT / "data/incidents/incidents.json").read_text(encoding="utf-8"))
EVALUATIONS = json.loads((ROOT / "data/evaluation/evaluation_scenarios.json").read_text(encoding="utf-8"))
ALARM_CODES = set(re.findall(r"^### ([A-Z]+_[A-Z]\d{2})\b", MANUAL, re.MULTILINE))
SECTION_TITLES = set(re.findall(r"^## \d+\. (.+)$", MANUAL, re.MULTILINE))


STATE_FIELDS = {"scenario_id", "description", "timestamp", "machine_id", "machine_mode", "running", "active_alarm", "safety_door_closed", "emergency_stop", "sensor_S12", "sensor_S08", "material_present", "axis_x_ready", "axis_y_ready", "drive_ready", "network_status", "cycle_time", "current_job", "job_validated", "safety_reset_required"}
INCIDENT_FIELDS = {"incident_id", "timestamp", "machine_id", "alarm_code", "symptoms", "relevant_machine_state", "confirmed_root_cause", "action_taken", "outcome", "operator_notes", "validated"}
EVAL_FIELDS = {"scenario_id", "operator_question", "machine_state", "expected_manual_section", "expected_alarm", "expected_diagnostic_direction", "expected_next_check"}


class PhaseOneDataTests(unittest.TestCase):
    def test_expected_dataset_sizes(self) -> None:
        self.assertGreaterEqual(len(ALARM_CODES), 10)
        self.assertGreaterEqual(len(STATES), 10)
        self.assertEqual(len(INCIDENTS), 30)
        self.assertGreaterEqual(len(EVALUATIONS), 20)

    def test_required_fields_present(self) -> None:
        for item in STATES:
            self.assertTrue(STATE_FIELDS.issubset(item))
        for item in INCIDENTS:
            self.assertTrue(INCIDENT_FIELDS.issubset(item))
            self.assertIsInstance(item["validated"], bool)
        for item in EVALUATIONS:
            self.assertTrue(EVAL_FIELDS.issubset(item))
            self.assertTrue(STATE_FIELDS.issubset(item["machine_state"]))

    def test_all_alarm_references_exist(self) -> None:
        for item in STATES:
            if item["active_alarm"]:
                self.assertIn(item["active_alarm"], ALARM_CODES)
        for item in INCIDENTS:
            self.assertIn(item["alarm_code"], ALARM_CODES)
        for item in EVALUATIONS:
            if item["expected_alarm"]:
                self.assertIn(item["expected_alarm"], ALARM_CODES)

    def test_evaluation_sections_exist(self) -> None:
        for item in EVALUATIONS:
            self.assertIn(item["expected_manual_section"], SECTION_TITLES)

    def test_machine_state_consistency(self) -> None:
        for item in STATES + [e["machine_state"] for e in EVALUATIONS]:
            self.assertIn(item["machine_mode"], {"OFF", "MANUAL", "AUTO"})
            self.assertIn(item["network_status"], {"OK", "DEGRADED", "I/O_NODE_OFFLINE"})
            if item["running"]:
                self.assertEqual(item["machine_mode"], "AUTO")
                self.assertIsNone(item["active_alarm"])
                self.assertTrue(item["safety_door_closed"] and item["sensor_S12"])
                self.assertFalse(item["emergency_stop"])
                self.assertTrue(item["axis_x_ready"] and item["axis_y_ready"] and item["drive_ready"])
                self.assertTrue(item["job_validated"])
            if item["emergency_stop"]:
                self.assertFalse(item["running"])
            if item["active_alarm"]:
                self.assertFalse(item["running"])
            if not item["material_present"]:
                self.assertFalse(item["sensor_S08"])
            if item["network_status"] == "I/O_NODE_OFFLINE":
                self.assertFalse(item["sensor_S12"])
                self.assertFalse(item["sensor_S08"])

    def test_unique_identifiers(self) -> None:
        for collection, field in ((STATES, "scenario_id"), (INCIDENTS, "incident_id"), (EVALUATIONS, "scenario_id")):
            values = [item[field] for item in collection]
            self.assertEqual(len(values), len(set(values)))


if __name__ == "__main__":
    unittest.main()
