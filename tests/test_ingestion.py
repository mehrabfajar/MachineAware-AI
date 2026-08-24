from __future__ import annotations

import unittest

from src.config import MANUAL_PATH
from src.ingestion import create_chunks, ingest_manual, load_manual, parse_sections


class IngestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.markdown = load_manual(MANUAL_PATH)
        cls.sections = parse_sections(cls.markdown)
        cls.chunks = create_chunks(cls.sections)

    def test_document_ingestion(self) -> None:
        self.assertIn("MA-200", self.markdown)
        self.assertEqual(len(self.sections), 13)
        self.assertEqual(self.sections[0].section_id, "1")

    def test_chunk_creation(self) -> None:
        self.assertGreaterEqual(len(self.chunks), 24)
        self.assertTrue(all(chunk.text.strip() for chunk in self.chunks))
        self.assertEqual(len({chunk.chunk_id for chunk in self.chunks}), len(self.chunks))

    def test_alarm_metadata_preserved(self) -> None:
        alarms = {chunk.alarm_code: chunk for chunk in self.chunks if chunk.alarm_code}
        self.assertEqual(len(alarms), 12)
        self.assertEqual(alarms["SAFETY_A17"].section_id, "13")
        self.assertEqual(alarms["SAFETY_A17"].chunk_type, "alarm")
        self.assertIn("Safety interlock incomplete", alarms["SAFETY_A17"].text)

    def test_ingest_convenience_function(self) -> None:
        self.assertEqual(ingest_manual(MANUAL_PATH), self.chunks)


if __name__ == "__main__":
    unittest.main()
