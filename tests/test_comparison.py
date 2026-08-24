from __future__ import annotations

import unittest

from src.comparison import FEEDBACK_KEY, RESULT_KEY, clear_stale_comparison_result, execute_comparison


class FakeManualAssistant:
    def __init__(self): self.calls = []
    def ask(self, question, history):
        self.calls.append((question, history))
        return type("Response", (), {"answer": f"Manual: {question}"})()


class FakeContextAssistant:
    def __init__(self): self.calls = []
    def ask(self, question, machine_state, history):
        self.calls.append((question, machine_state, history))
        return type("Response", (), {"answer": f"Context: {machine_state['scenario_id']}"})()


class ComparisonStateTests(unittest.TestCase):
    def setUp(self):
        self.manual = FakeManualAssistant()
        self.context = FakeContextAssistant()
        self.ms001 = {"scenario_id": "MS-001", "network_status": "OK"}
        self.ms008 = {"scenario_id": "MS-008", "network_status": "FAULT"}

    def test_scenario_change_clears_old_result_and_feedback(self):
        old = execute_comparison(self.manual, self.context, "MS-001", "Why is AUTO blocked?", self.ms001)
        state = {RESULT_KEY: old, FEEDBACK_KEY: {"manual": object(), "context": object()}}

        cleared = clear_stale_comparison_result(state, "MS-008", "Why are multiple sensor signals missing?")

        self.assertTrue(cleared)
        self.assertNotIn(RESULT_KEY, state)
        self.assertNotIn(FEEDBACK_KEY, state)

    def test_question_change_clears_old_result(self):
        old = execute_comparison(self.manual, self.context, "MS-001", "Old question", self.ms001)
        state = {RESULT_KEY: old}
        self.assertTrue(clear_stale_comparison_result(state, "MS-001", "New question"))
        self.assertNotIn(RESULT_KEY, state)

    def test_matching_inputs_keep_result(self):
        result = execute_comparison(self.manual, self.context, "MS-008", "Why are signals missing?", self.ms008)
        state = {RESULT_KEY: result}
        self.assertFalse(clear_stale_comparison_result(state, "MS-008", "Why are signals missing?"))
        self.assertIs(state[RESULT_KEY], result)

    def test_new_run_is_bound_to_ms008_and_replaces_ms001(self):
        state = {RESULT_KEY: execute_comparison(self.manual, self.context, "MS-001", "Why is AUTO blocked?", self.ms001)}
        clear_stale_comparison_result(state, "MS-008", "Why are multiple sensor signals missing?")
        state[RESULT_KEY] = execute_comparison(self.manual, self.context, "MS-008", "Why are multiple sensor signals missing?", self.ms008)

        result = state[RESULT_KEY]
        self.assertEqual(result["scenario_id"], "MS-008")
        self.assertEqual(result["question"], "Why are multiple sensor signals missing?")
        self.assertTrue(result["run_id"])
        self.assertTrue(result["timestamp"])

    def test_context_receives_selected_ms008_state(self):
        execute_comparison(self.manual, self.context, "MS-008", "Why are multiple sensor signals missing?", self.ms008)
        question, received_state, history = self.context.calls[-1]
        self.assertEqual(question, "Why are multiple sensor signals missing?")
        self.assertIs(received_state, self.ms008)
        self.assertEqual(received_state["scenario_id"], "MS-008")
        self.assertEqual(history, [])

    def test_manual_receives_no_machine_state(self):
        execute_comparison(self.manual, self.context, "MS-008", "Why are multiple sensor signals missing?", self.ms008)
        self.assertEqual(self.manual.calls[-1], ("Why are multiple sensor signals missing?", []))


if __name__ == "__main__":
    unittest.main()
