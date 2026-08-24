from __future__ import annotations

import hashlib
import re
import unittest

import numpy as np

from src.config import INCIDENTS_PATH, MACHINE_STATES_PATH
from src.incident_retrieval import IncidentRetriever, load_incidents, state_similarity
from src.machine_state import get_machine_state, load_machine_states


class HashEmbedder:
    dimension = 256
    def encode(self, texts):
        vectors = np.zeros((len(texts), self.dimension), dtype="float32")
        for row, text in enumerate(texts):
            for token in re.findall(r"[a-z0-9_-]+", text.lower()):
                digest = hashlib.md5(token.encode()).digest()
                vectors[row, int.from_bytes(digest[:2], "little") % self.dimension] += 1
            norm = np.linalg.norm(vectors[row])
            if norm:
                vectors[row] /= norm
        return vectors


class IncidentRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.incidents = load_incidents(INCIDENTS_PATH)
        cls.states = load_machine_states(MACHINE_STATES_PATH)
        cls.retriever = IncidentRetriever(cls.incidents, HashEmbedder())

    def test_exact_alarm_match(self):
        results = self.retriever.search("Why is the safety interlock incomplete?", get_machine_state(self.states, "MS-002"))
        self.assertTrue(results)
        self.assertTrue(all(item.incident["alarm_code"] == "SAFETY_A17" for item in results[:2]))
        self.assertEqual(results[0].alarm_match, 1.0)

    def test_state_similarity(self):
        current = {"safety_door_closed": True, "sensor_S12": False, "network_status": "OK"}
        same = {"safety_door_closed": True, "sensor_S12": False, "network_status": "OK"}
        different = {"safety_door_closed": False, "sensor_S12": True, "network_status": "I/O_NODE_OFFLINE"}
        self.assertEqual(state_similarity(current, same), 1.0)
        self.assertEqual(state_similarity(current, different), 0.0)

    def test_validated_incident_weighting(self):
        base = dict(self.incidents[0])
        valid = dict(base, incident_id="VALID", validated=True)
        invalid = dict(base, incident_id="INVALID", validated=False)
        retriever = IncidentRetriever([invalid, valid], HashEmbedder())
        results = retriever.search("SAFETY_A17 door closed S12 false", get_machine_state(self.states, "MS-002"), minimum_score=0)
        self.assertEqual(results[0].incident["incident_id"], "VALID")
        self.assertAlmostEqual(results[0].total_score - results[1].total_score, 0.10, places=5)

    def test_no_relevant_incident(self):
        unrelated = dict(self.incidents[0], alarm_code="UNRELATED_Z99", symptoms="purple weather balloon", relevant_machine_state={}, validated=False)
        retriever = IncidentRetriever([unrelated], HashEmbedder())
        state = {"active_alarm": None, "machine_mode": "OFF"}
        self.assertEqual(retriever.search("What is the cafeteria menu?", state), [])

    def test_only_top_three_returned(self):
        results = self.retriever.search("S08 false with workpiece present", get_machine_state(self.states, "MS-009"), top_k=20)
        self.assertLessEqual(len(results), 3)


if __name__ == "__main__":
    unittest.main()
