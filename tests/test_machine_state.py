from __future__ import annotations

import unittest

from src.config import MACHINE_STATES_PATH
from src.machine_state import get_machine_state, load_machine_states


class MachineStateTests(unittest.TestCase):
    def test_load_and_select_state(self) -> None:
        states = load_machine_states(MACHINE_STATES_PATH)
        self.assertEqual(len(states), 13)
        selected = get_machine_state(states, "MS-002")
        self.assertEqual(selected["active_alarm"], "SAFETY_A17")
        self.assertTrue(selected["safety_door_closed"])
        self.assertFalse(selected["sensor_S12"])

    def test_unknown_scenario(self) -> None:
        with self.assertRaises(KeyError):
            get_machine_state(load_machine_states(MACHINE_STATES_PATH), "MS-999")


if __name__ == "__main__":
    unittest.main()
