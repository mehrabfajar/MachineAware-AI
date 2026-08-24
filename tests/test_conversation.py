from __future__ import annotations

import unittest

from src.conversation import CONTEXT_MODE, MANUAL_MODE, append_turn, bind_context_scenario, clear_conversation, ensure_conversation_state, prompt_history, retrieval_query


class ConversationTests(unittest.TestCase):
    def test_separate_histories(self):
        state = {}
        ensure_conversation_state(state)
        append_turn(state, MANUAL_MODE, "user", "manual question")
        append_turn(state, CONTEXT_MODE, "user", "context question", scenario_id="MS-002")
        self.assertEqual(len(state["manual_history"]), 1)
        self.assertEqual(len(state["context_history"]), 1)
        self.assertNotEqual(state["manual_history"], state["context_history"])

    def test_follow_up_query_uses_prior_user_turns(self):
        history = [
            {"mode": MANUAL_MODE, "role": "user", "content": "Door is closed but S12 is false"},
            {"mode": MANUAL_MODE, "role": "assistant", "content": "Inspect the documented possibilities"},
        ]
        query = retrieval_query("What should I check first?", history, MANUAL_MODE)
        self.assertIn("S12 is false", query)
        self.assertIn("What should I check first?", query)
        self.assertNotIn("Inspect the documented possibilities", query)

    def test_mode_switch_does_not_leak_context(self):
        mixed = [
            {"mode": CONTEXT_MODE, "role": "assistant", "content": "Current S12 is false and INC-001 is similar", "machine_state": {"sensor_S12": False}},
            {"mode": MANUAL_MODE, "role": "user", "content": "Why will it not start?"},
        ]
        manual = prompt_history(mixed, MANUAL_MODE)
        self.assertNotIn("S12 is false", manual)
        self.assertNotIn("INC-001", manual)
        self.assertNotIn("machine_state", manual)

    def test_clear_and_new_conversation(self):
        state = {}
        append_turn(state, MANUAL_MODE, "user", "m")
        append_turn(state, CONTEXT_MODE, "user", "c")
        clear_conversation(state, MANUAL_MODE)
        self.assertEqual(state["manual_history"], [])
        self.assertEqual(len(state["context_history"]), 1)
        clear_conversation(state)
        self.assertEqual(state["manual_history"], [])
        self.assertEqual(state["context_history"], [])

    def test_context_scenario_is_retained_then_resets_on_change(self):
        state = {}
        self.assertFalse(bind_context_scenario(state, "MS-002"))
        append_turn(state, CONTEXT_MODE, "user", "What should I check?", scenario_id="MS-002")
        self.assertFalse(bind_context_scenario(state, "MS-002"))
        self.assertEqual(len(state["context_history"]), 1)
        self.assertTrue(bind_context_scenario(state, "MS-008"))
        self.assertEqual(state["context_history"], [])
        self.assertEqual(state["context_scenario_id"], "MS-008")

    def test_manual_prompt_history_never_contains_machine_state_metadata(self):
        history = [{"mode": MANUAL_MODE, "role": "user", "content": "Generic start question", "machine_state": {"active_alarm": "SAFETY_A17"}}]
        rendered = prompt_history(history, MANUAL_MODE)
        self.assertEqual(rendered, "USER: Generic start question")
        self.assertNotIn("SAFETY_A17", rendered)


if __name__ == "__main__":
    unittest.main()
