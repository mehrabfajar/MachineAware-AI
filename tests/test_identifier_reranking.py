from __future__ import annotations

import unittest

from src.models import ManualChunk
from src.retrieval import _identifier_boost, _query_identifiers


class IdentifierRerankingTests(unittest.TestCase):
    def test_extracts_alarm_and_sensor_ids(self):
        self.assertEqual(_query_identifiers("SAFETY_A17 with S12 and S08"), {"SAFETY_A17", "S12", "S08"})

    def test_matching_chunk_receives_boost(self):
        chunk = ManualChunk("c", "5", "Safety", "Inspect sensor S12", "SAFETY_A17", "alarm")
        identifiers = _query_identifiers("SAFETY_A17 and S12")
        self.assertEqual(_identifier_boost(identifiers, chunk), 0.35)
        self.assertEqual(_identifier_boost({"S08"}, chunk), 0.0)


if __name__ == "__main__":
    unittest.main()
