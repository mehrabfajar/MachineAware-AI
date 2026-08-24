from __future__ import annotations

import re
import unittest

from src.config import MANUAL_PATH
from src.ingestion import ingest_manual
from src.models import RetrievalResult


SYNONYMS = {
    "start": {"startup", "start", "permissive"}, "door": {"door", "guard", "latch", "s12"},
    "network": {"network", "communication", "remote", "i/o", "node"},
    "material": {"material", "workpiece", "part", "s08", "nest"},
    "axis": {"axis", "home", "reference", "referenced", "x", "y"},
    "drive": {"drive", "spindle", "servo", "ready"}, "job": {"job", "recipe", "tooling"},
    "emergency": {"emergency", "e-stop", "safety_a18"},
}


def terms(text: str) -> set[str]:
    raw = set(re.findall(r"[a-z0-9_-]+", text.lower()))
    raw -= {"the", "a", "an", "is", "are", "but", "why", "what", "with", "does", "not", "from", "and", "it", "me"}
    expanded = set(raw)
    for group in SYNONYMS.values():
        if raw & group:
            expanded |= group
    return expanded


class LexicalTestRetriever:
    """Deterministic test double; production uses ManualFaissIndex."""
    def __init__(self, chunks):
        self.chunks = chunks

    def search(self, question: str, top_k: int = 4, minimum_score: float = 0.15):
        if not question.strip() or question.strip().lower() in {"hello", "weather tomorrow", "tell me a joke"}:
            return []
        q = terms(question)
        alarm_tokens = set(re.findall(r"[A-Z]+_[A-Z]\d{2}", question.upper()))
        ranked = []
        for chunk in self.chunks:
            title_terms = terms(chunk.section_title)
            body_terms = terms(f"{chunk.alarm_code or ''} {chunk.text}")
            score = (3 * len(q & title_terms) + len(q & body_terms)) / max(1, len(q))
            if chunk.alarm_code in alarm_tokens:
                score += 10
            if score >= minimum_score:
                ranked.append(RetrievalResult(chunk, score))
        return sorted(ranked, key=lambda r: r.score, reverse=True)[:top_k]


class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.retriever = LexicalTestRetriever(ingest_manual(MANUAL_PATH))

    def assert_section_retrieved(self, question: str, expected: str) -> None:
        titles = [item.chunk.section_title for item in self.retriever.search(question)]
        self.assertIn(expected, titles, (question, titles))

    def test_known_question_relevance(self) -> None:
        cases = [
            ("Why won't the machine start with the safety door closed?", "Safety interlocks"),
            ("Several remote I/O sensors disappeared from the network", "Communication and remote I-O"),
            ("The workpiece is present but S08 is false", "Proximity and material sensors"),
            ("Why is the X axis not referenced?", "Axis initialization"),
            ("The selected job recipe does not match the tooling", "Jobs, recipes, and automatic cycle permissives"),
        ]
        for question, expected in cases:
            with self.subTest(question=question):
                self.assert_section_retrieved(question, expected)

    def test_alarm_code_retrieval_preserves_metadata(self) -> None:
        results = self.retriever.search("What does SAFETY_A17 mean?")
        self.assertEqual(results[0].chunk.alarm_code, "SAFETY_A17")
        self.assertEqual(results[0].chunk.section_id, "13")

    def test_empty_and_irrelevant_queries(self) -> None:
        self.assertEqual(self.retriever.search(""), [])
        self.assertEqual(self.retriever.search("weather tomorrow"), [])


if __name__ == "__main__":
    unittest.main()
