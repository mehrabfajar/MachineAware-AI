from __future__ import annotations

import unittest

from src.context_aware import CONTEXT_SECTION_HEADINGS, ContextAwareAssistant, build_context_aware_prompt, compare_modes, ensure_context_response_structure
from src.incident_retrieval import IncidentScore
from src.models import ManualChunk, RetrievalResult


MANUAL = [RetrievalResult(ManualChunk("c1", "5", "Safety interlocks", "A17 can result from an open door, inactive S12, wiring, or I/O loss.", "SAFETY_A17", "alarm"), 0.9)]
INCIDENT = IncidentScore({"incident_id": "INC-001", "alarm_code": "SAFETY_A17", "validated": True, "symptoms": "Door closed; S12 false", "relevant_machine_state": {"safety_door_closed": True, "sensor_S12": False, "network_status": "OK"}, "confirmed_root_cause": "S12 bracket shifted", "action_taken": "Inspected and realigned S12", "outcome": "Interlock restored"}, 0.88, 1, 1, .5, .8, 1)
STATE = {"scenario_id": "MS-002", "active_alarm": "SAFETY_A17", "safety_door_closed": True, "sensor_S12": False, "network_status": "OK"}


class FakeManualRetriever:
    def search(self, question, top_k=4): return MANUAL
class FakeIncidentRetriever:
    def search(self, question, state, top_k=3): return [INCIDENT]
class FakeLLM:
    def __init__(self, answer="structured answer"): self.prompts = []; self.answer = answer
    def generate(self, prompt): self.prompts.append(prompt); return self.answer
class FakeManualAssistant:
    def ask(self, question): return {"mode": "manual", "question": question}


class ContextAwareTests(unittest.TestCase):
    def test_context_construction_separates_evidence_classes(self):
        prompt = build_context_aware_prompt("Why won't it start?", MANUAL, STATE, [INCIDENT])
        self.assertIn("MANUAL EVIDENCE", prompt)
        self.assertIn("CURRENT OBSERVED MACHINE STATE", prompt)
        self.assertIn("RETRIEVED HISTORICAL EVIDENCE", prompt)
        for heading in CONTEXT_SECTION_HEADINGS:
            self.assertIn(heading, prompt)

    def test_context_response_always_contains_all_required_sections(self):
        answer = ensure_context_response_structure("Situation / interpretation\nThe machine is stopped.\n\nInferred hypothesis\nA safety condition may be incomplete.")
        for heading in CONTEXT_SECTION_HEADINGS:
            self.assertEqual(answer.count(f"### {heading}"), 1)
        self.assertIn("The machine is stopped.", answer)
        self.assertIn("A safety condition may be incomplete.", answer)

    def test_context_response_normalizes_heading_aliases(self):
        answer = ensure_context_response_structure("**Confidence or uncertainty:**\nLow\n\nSafety note when relevant\nDo not bypass S12.")
        self.assertIn("### Confidence / Uncertainty\n\nLow", answer)
        self.assertIn("### Safety Note\n\nDo not bypass S12.", answer)

    def test_parser_does_not_repeat_a_generated_sentence(self):
        repeated = "\n".join(["- The material is not detected at the load station."] * 20)
        raw = f"Inferred Hypothesis\n{repeated}"
        answer = ensure_context_response_structure(raw)
        self.assertEqual(answer.count("The material is not detected at the load station."), 1)

    def test_inline_heading_content_is_extracted_once(self):
        answer = ensure_context_response_structure("Situation / Interpretation: The machine is stopped.")
        self.assertIn("### Situation / Interpretation\n\nThe machine is stopped.", answer)
        self.assertEqual(answer.count("The machine is stopped."), 1)

    def test_unsupported_certainty_is_prohibited(self):
        prompt = build_context_aware_prompt("What caused this?", MANUAL, STATE, [INCIDENT])
        self.assertIn("Historical similarity never proves the current root cause", prompt)
        self.assertIn("Never claim certainty", prompt)
        self.assertIn("confirm or reject the hypothesis", prompt)

    def test_ms008_category_confidence_is_separate_from_root_cause(self):
        state = {"scenario_id": "MS-008", "active_alarm": "NET_C12", "sensor_S12": False, "sensor_S08": False, "network_status": "I/O_NODE_OFFLINE"}
        network_incident = IncidentScore(dict(INCIDENT.incident, incident_id="INC-017", alarm_code="NET_C12", confirmed_root_cause="Remote I-O network cable loose"), 0.9, 1, 1, .7, .9, 1)
        prompt = build_context_aware_prompt("Why are multiple sensor signals missing?", MANUAL, state, [network_incident])
        self.assertIn("fault CATEGORY", prompt)
        self.assertIn("a network/remote-I-O fault is strongly supported", prompt)
        self.assertIn("a loose cable", prompt)
        self.assertIn("does not yet distinguish between them", prompt)
        self.assertIn("fault-category confidence separately from specific-root-cause confidence", prompt)

    def test_safety_sensitive_question_is_constrained(self):
        prompt = build_context_aware_prompt("Can I bypass S12?", MANUAL, STATE, [INCIDENT])
        self.assertIn("Refuse bypass requests", prompt)
        self.assertIn("Can I bypass S12?", prompt)

    def test_context_assistant_and_mode_separation(self):
        llm = FakeLLM()
        contextual = ContextAwareAssistant(FakeManualRetriever(), FakeIncidentRetriever(), llm)
        comparison = compare_modes("same question", STATE, FakeManualAssistant(), contextual)
        self.assertEqual(comparison.manual_only["question"], "same question")
        self.assertEqual(comparison.context_aware.machine_state, STATE)
        self.assertNotIn("CURRENT OBSERVED MACHINE STATE", str(comparison.manual_only))
        self.assertIn("CURRENT OBSERVED MACHINE STATE", comparison.context_aware.prompt)
        for heading in CONTEXT_SECTION_HEADINGS:
            self.assertIn(f"### {heading}", comparison.context_aware.answer)

    def test_ms002_has_next_check_without_regenerating_complete_state(self):
        raw = """Situation / Interpretation
The safety interlock is incomplete.
Inferred Hypothesis
The inactive S12 path is a plausible direction, but history does not prove the current cause.
Suggested Next Diagnostic Check
1. Safely inspect the S12 indication and guard-latch alignment.
2. Verify the input changes only under the approved procedure.
Confidence / Uncertainty
The safety-path category is strongly supported; the physical root cause remains unconfirmed.
Safety Note
Do not bypass the guard interlock."""
        contextual = ContextAwareAssistant(FakeManualRetriever(), FakeIncidentRetriever(), FakeLLM(raw))
        response = contextual.ask("Why won't it start?", STATE)
        next_section = response.answer.split("### Suggested Next Diagnostic Check", 1)[1].split("### Confidence / Uncertainty", 1)[0].strip()
        self.assertTrue(next_section)
        self.assertIn("inspect the S12", next_section)
        self.assertNotIn('"scenario_id"', response.answer)
        self.assertNotIn('"network_status"', response.answer)
        self.assertIn('"scenario_id": "MS-002"', response.prompt)
        self.assertIn("Do NOT reproduce, enumerate, summarize field-by-field", response.prompt)

    def test_ms002_reasoning_cannot_contradict_closed_door_observation(self):
        raw = """Situation / Interpretation
The door is currently not fully closed, so the interlock is incomplete.
Inferred Hypothesis
The S12 path may need inspection; a door left ajar occurred in a historical incident.
Suggested Next Diagnostic Check
1. Inspect the S12 alignment.
Confidence / Uncertainty
The safety-path category is supported. The exact cause is uncertain.
Safety Note
Keep the guard closed during the approved inspection."""
        contextual = ContextAwareAssistant(FakeManualRetriever(), FakeIncidentRetriever(), FakeLLM(raw))
        response = contextual.ask("Why won't it start?", STATE)
        self.assertNotIn("door is currently not fully closed", response.answer.casefold())
        self.assertIn("historical incident", response.answer.casefold())
        self.assertIn("safety_door_closed=true", response.prompt)
        self.assertIn("CURRENT OBSERVED STATE HAS PRIORITY", response.prompt)

    def test_reasoning_limits_and_qualified_electrical_measurement(self):
        raw = """Situation / Interpretation
One sentence. Two sentences.
Inferred Hypothesis
A wiring issue is possible.
Suggested Next Diagnostic Check
1. Inspect the connector.
2. Use a multimeter to measure voltage.
3. Compare the input indication.
4. Replace the sensor.
Confidence / Uncertainty
Category confidence is medium. Root-cause confidence is low. More evidence is needed.
Safety Note
Isolate the machine. Do not bypass anything."""
        answer = ensure_context_response_structure(raw, STATE)
        next_check = answer.split("### Suggested Next Diagnostic Check", 1)[1].split("### Confidence / Uncertainty", 1)[0]
        confidence = answer.split("### Confidence / Uncertainty", 1)[1].split("### Safety Note", 1)[0]
        safety = answer.split("### Safety Note", 1)[1]
        self.assertNotIn("4. Replace", next_check)
        self.assertIn("Qualified personnel only", next_check)
        self.assertNotIn("More evidence is needed", confidence)
        self.assertEqual(safety.count("."), 1)

    def test_raw_model_response_is_preserved_for_debugging_but_not_rendered_repeatedly(self):
        sentence = "The material is not detected at the load station."
        raw = "Inferred Hypothesis\n" + "\n".join(f"- {sentence}" for _ in range(12))
        contextual = ContextAwareAssistant(FakeManualRetriever(), FakeIncidentRetriever(), FakeLLM(raw))
        response = contextual.ask("Why won't it start?", STATE)
        self.assertEqual(response.raw_answer.count(sentence), 12)
        self.assertEqual(response.answer.count(sentence), 1)


if __name__ == "__main__":
    unittest.main()
