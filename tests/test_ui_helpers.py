from __future__ import annotations

import ast
import tomllib
import unittest
from pathlib import Path

from src.ui_helpers import display_value, filter_incidents, state_rows, state_severity


class UIHelperTests(unittest.TestCase):
    def test_feedback_reason_uses_placeholder_not_blank_option(self):
        source = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
        self.assertIn('index=None,placeholder="Choose an option"', source)
        self.assertNotIn('st.selectbox("Why?",["",', source)

    def setUp(self):
        self.state = {"active_alarm": "SAFETY_A17", "network_status": "OK", "emergency_stop": False, "sensor_S12": False, "sensor_S08": True, "drive_ready": True, "cycle_time": 42.8}

    def test_display_values(self):
        self.assertEqual(display_value("running", True), "Yes")
        self.assertEqual(display_value("cycle_time", 42.8), "42.8 s")
        self.assertEqual(display_value("active_alarm", None), "None")

    def test_abnormal_state_classification(self):
        self.assertEqual(state_severity("active_alarm", "SAFETY_A17", self.state), "warning")
        self.assertEqual(state_severity("sensor_S12", False, self.state), "warning")
        self.assertEqual(state_severity("network_status", "OK", self.state), "normal")

    def test_incident_filtering(self):
        incidents = [
            {"incident_id": "I1", "alarm_code": "A1", "symptoms": "door open", "confirmed_root_cause": "door", "action_taken": "close", "outcome": "ok", "operator_notes": ""},
            {"incident_id": "I2", "alarm_code": "A2", "symptoms": "network offline", "confirmed_root_cause": "cable", "action_taken": "inspect", "outcome": "ok", "operator_notes": "loose"},
        ]
        self.assertEqual([x["incident_id"] for x in filter_incidents(incidents, "A2")], ["I2"])
        self.assertEqual([x["incident_id"] for x in filter_incidents(incidents, search="cable")], ["I2"])
        self.assertEqual(filter_incidents(incidents, search="spindle"), [])

    def test_state_rows_include_expected_fields(self):
        rows = {row["key"]: row for row in state_rows(self.state)}
        self.assertIn("sensor_S12", rows)
        self.assertEqual(rows["sensor_S12"]["severity"], "warning")

    def test_chat_blocks_do_not_use_inline_conditional_expressions(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        tree = ast.parse(app_path.read_text(encoding="utf-8"))
        unsafe = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.With, ast.AsyncWith)):
                unsafe.extend(
                    statement for statement in node.body
                    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.IfExp)
                )
        self.assertEqual(unsafe, [], "Inline conditional expressions in Streamlit context blocks can trigger magic rendering errors")

    def test_custom_surfaces_use_theme_aware_colors(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        source = app_path.read_text(encoding="utf-8")
        self.assertIn("background:var(--secondary-background-color)", source)
        self.assertIn("color:var(--text-color)", source)
        self.assertNotIn("background:#fff", source)
        self.assertNotIn("background:#fbfcfc", source)

    def test_runtime_and_safety_summary_is_not_duplicated(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        source = app_path.read_text(encoding="utf-8")
        self.assertEqual(source.count("Advisory only · No PLC control · Human verification required"), 1)
        self.assertEqual(source.count("Local · Offline-capable · Research prototype"), 1)

    def test_primary_accent_uses_industrial_teal(self):
        config_path = Path(__file__).resolve().parents[1] / ".streamlit" / "config.toml"
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))
        self.assertNotIn("primaryColor", config["theme"])
        self.assertEqual(config["theme"]["light"]["primaryColor"], "#2F7D6D")
        self.assertEqual(config["theme"]["dark"]["primaryColor"], "#4FAE99")
        self.assertEqual(config["theme"]["light"]["buttonRadius"], "full")
        self.assertEqual(config["theme"]["dark"]["buttonRadius"], "full")

    def test_interface_uses_clean_font_and_rounded_controls(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        source = app_path.read_text(encoding="utf-8")
        self.assertIn('"Segoe UI Variable","Segoe UI",Inter,ui-sans-serif', source)
        self.assertIn(".stButton button{border-radius:999px!important", source)
        self.assertIn('div[data-testid="stChatInput"]{border:1px solid rgba(128,128,128,.32);border-radius:999px!important', source)
        self.assertIn('[data-testid="stExpander"]{border:1px solid', source)
        self.assertIn("border-radius:14px", source)

    def test_material_icons_keep_their_icon_font(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        source = app_path.read_text(encoding="utf-8")
        self.assertNotIn('html,body,[class*="st-"]', source)
        self.assertIn('span.material-symbols-rounded,span.material-symbols-outlined,[data-testid="stIconMaterial"]', source)
        self.assertIn('font-family:"Material Symbols Rounded"!important', source)

    def test_chat_submission_rerenders_before_generation(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        source = app_path.read_text(encoding="utf-8")
        self.assertIn('pending_key = f"pending_{mode}_question"', source)
        self.assertIn('st.session_state[pending_key]={"question":question', source)
        self.assertIn("st.rerun()", source)
        self.assertLess(
            source.index('question=st.chat_input("Ask MachineAware AI…")'),
            source.index("if pending_key in st.session_state:"),
        )
        self.assertIn("position:fixed;bottom:1rem", source)
        self.assertIn('[data-testid="stExpander"]:hover', source)

    def test_context_answers_render_as_markdown_in_assistant_and_comparison(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        source = app_path.read_text(encoding="utf-8")
        self.assertIn('if mode==CONTEXT_MODE:st.caption("Generated reasoning")', source)
        self.assertIn('st.markdown(turn["content"]); response=turn.get("response")', source)
        self.assertIn('st.markdown(response.answer)', source)
        self.assertEqual(source.count('st.markdown(response.answer)'), 1)
        for label in ("Current Machine State", "Retrieved Manual Evidence / Sources", "Retrieved Historical Incidents"):
            self.assertIn(label, source)


if __name__ == "__main__":
    unittest.main()
