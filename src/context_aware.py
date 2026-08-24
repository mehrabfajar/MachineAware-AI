"""Context-Aware prompt assembly and assistant orchestration."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import re
from typing import Any

from .incident_retrieval import IncidentScore
from .llm import LLMProvider
from .models import RetrievalResult
from .conversation import CONTEXT_MODE, prompt_history, retrieval_query


logger = logging.getLogger(__name__)


CONTEXT_SECTION_HEADINGS = (
    "Situation / Interpretation",
    "Inferred Hypothesis",
    "Suggested Next Diagnostic Check",
    "Confidence / Uncertainty",
    "Safety Note",
)


CONTEXT_RULES = """You are MachineAware AI in Context-Aware RAG mode, a research decision-support assistant.
Use only the supplied manual evidence, observed machine state, and retrieved historical incidents.
Explicitly distinguish: (1) documented fact, (2) current observed state, (3) historical evidence, and (4) inferred hypothesis.
The application renders the current machine state, retrieved manual sources, and retrieved historical incidents directly. Do NOT reproduce, enumerate, summarize field-by-field, or create separate sections for those deterministic evidence records. Use them only to reason.
CURRENT OBSERVED STATE HAS PRIORITY OVER ALL HISTORICAL INCIDENTS. Never contradict any current state field. For example, when safety_door_closed=true, do not say or imply that the door is currently open, ajar, or not fully closed. A conflicting condition from an incident may be mentioned only as a clearly labeled historical alternative that is not a current observation.
Current machine state may strongly support a fault CATEGORY or immediate diagnostic direction. Historical incidents may rank specific hypotheses within that category. Historical similarity never proves the current root cause. It may only increase or decrease plausibility.
Never state that a specific component failure or historical cause "is the root cause", "is the most likely root cause", "caused the current fault", or is confirmed without direct current evidence that distinguishes it from competing explanations. Say, for example, "a network/remote-I-O fault is strongly supported" while describing "a loose cable" only as one plausible historical match. When history contains alternatives such as loose cabling and duplicate addressing, explicitly state that available current evidence does not yet distinguish between them.
Report fault-category confidence separately from specific-root-cause confidence. Never claim certainty without direct evidence; recommend a safe diagnostic check that could confirm or reject the hypothesis, including each specific alternative under consideration.
Do not invent values, instructions, incidents, or citations. Never issue machine-control commands, PLC instructions, interlock overrides, or safety-bypass advice. Refuse bypass requests. Do not recommend a multimeter, voltmeter, continuity tester, electrical measurement, or live electrical testing unless the step explicitly assigns that work to qualified personnel.
Use exactly these headings:
Situation / Interpretation
Inferred Hypothesis
Suggested Next Diagnostic Check
Confidence / Uncertainty
Safety Note
Include every heading in every response. Do not add evidence-list sections. Keep the complete response concise:
- Situation / Interpretation: 1–2 sentences.
- Inferred Hypothesis: 1–3 sentences.
- Suggested Next Diagnostic Check: no more than 3 numbered steps.
- Confidence / Uncertainty: 1–2 sentences, separating fault-category confidence from specific-root-cause confidence.
- Safety Note: exactly 1 concise sentence tied to the proposed diagnostic action.
If a section has no supporting evidence, state that explicitly rather than omitting it."""


def _is_historical_line(line: str) -> bool:
    value = line.casefold()
    return any(marker in value for marker in ("historical", "previous incident", "past incident", "past case", "retrieved incident"))


def _remove_observed_state_contradictions(lines: list[str], machine_state: dict[str, Any] | None) -> list[str]:
    if not machine_state:
        return lines
    checks: list[tuple[bool, tuple[str, ...]]] = []
    if machine_state.get("safety_door_closed") is True:
        checks.append((True, ("door is open", "door is currently open", "door is ajar", "door is currently ajar", "door is not closed", "door is not fully closed", "door is currently not fully closed", "door may not be fully closed")))
    elif machine_state.get("safety_door_closed") is False:
        checks.append((True, ("door is closed", "door is fully closed")))
    if machine_state.get("emergency_stop") is False:
        checks.append((True, ("emergency stop is active", "e-stop is active", "emergency stop is pressed", "e-stop is pressed")))
    elif machine_state.get("emergency_stop") is True:
        checks.append((True, ("emergency stop is not active", "e-stop is not active", "emergency stop is released", "e-stop is released")))
    if machine_state.get("drive_ready") is True:
        checks.append((True, ("drive is not ready", "drive is unready")))
    elif machine_state.get("drive_ready") is False:
        checks.append((True, ("drive is ready",)))
    if machine_state.get("network_status") == "OK":
        checks.append((True, ("network is offline", "network is down", "network is faulty", "network has failed")))
    kept = []
    for line in lines:
        lowered = line.casefold()
        contradicts = any(any(phrase in lowered for phrase in phrases) for enabled, phrases in checks if enabled)
        if contradicts and not _is_historical_line(line):
            logger.debug("Removed Context-Aware statement that contradicted current observed state: %s", line)
            continue
        kept.append(line)
    return kept


def _limit_sentences(text: str, maximum: int) -> str:
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]
    return " ".join(sentences[:maximum])


def ensure_context_response_structure(answer: str, machine_state: dict[str, Any] | None = None) -> str:
    """Normalize Context-Aware output and retain all required evidence sections."""
    aliases = {
        "situation / interpretation": "Situation / Interpretation",
        "inferred hypothesis": "Inferred Hypothesis",
        "suggested next diagnostic check": "Suggested Next Diagnostic Check",
        "confidence / uncertainty": "Confidence / Uncertainty",
        "confidence or uncertainty": "Confidence / Uncertainty",
        "safety note": "Safety Note",
        "safety note when relevant": "Safety Note",
    }
    sections = {heading: [] for heading in CONTEXT_SECTION_HEADINGS}
    deterministic_headings = {
        "documented facts", "current observed state", "current machine state",
        "historical evidence", "retrieved manual evidence / sources",
        "retrieved historical incidents",
    }
    current: str | None = None
    preamble: list[str] = []
    for line in answer.strip().splitlines():
        candidate_line = re.sub(r"^#{1,6}\s*", "", line).strip().strip("*_").strip()
        candidate_lower = candidate_line.lower()
        matched_heading = None
        inline_content = ""
        for alias, canonical in aliases.items():
            if candidate_lower.rstrip(":").strip() == alias:
                matched_heading = canonical
                break
            prefix = f"{alias}:"
            if candidate_lower.startswith(prefix):
                matched_heading = canonical
                inline_content = candidate_line[len(prefix):].strip()
                break
        deterministic_heading = any(
            candidate_lower.rstrip(":").strip() == heading or candidate_lower.startswith(f"{heading}:")
            for heading in deterministic_headings
        )
        if matched_heading:
            current = matched_heading
            if inline_content:
                sections[current].append(inline_content)
        elif deterministic_heading:
            current = "__deterministic_evidence__"
        elif current == "__deterministic_evidence__":
            continue
        elif current is None:
            preamble.append(line)
        else:
            sections[current].append(line)
    if preamble:
        sections["Situation / Interpretation"] = preamble + sections["Situation / Interpretation"]
    missing = {
        "Situation / Interpretation": "No separate situation interpretation was stated in the generated response.",
        "Inferred Hypothesis": "No separate inferred hypothesis was stated in the generated response.",
        "Suggested Next Diagnostic Check": "No separate next diagnostic check was stated in the generated response.",
        "Confidence / Uncertainty": "No separate confidence assessment was stated in the generated response.",
        "Safety Note": "No additional safety note was stated. Follow approved procedures and do not bypass protective systems.",
    }
    blocks = []
    for heading in CONTEXT_SECTION_HEADINGS:
        unique_lines = []
        seen_lines = set()
        for line in sections[heading]:
            comparison = re.sub(r"^\s*(?:[-*+] |\d+[.)] )", "", line).strip().casefold()
            if comparison and comparison in seen_lines:
                continue
            if comparison:
                seen_lines.add(comparison)
            unique_lines.append(line)
        unique_lines = _remove_observed_state_contradictions(unique_lines, machine_state)
        content = "\n".join(unique_lines).strip() or missing[heading]
        if heading == "Suggested Next Diagnostic Check":
            numbered = [line for line in content.splitlines() if re.match(r"^\s*\d+[.)]\s+", line)]
            if numbered:
                content = "\n".join(numbered[:3])
            else:
                content = _limit_sentences(content, 3)
            electrical = re.search(r"\b(multimeter|voltmeter|continuity tester|continuity test|measure (?:voltage|current|resistance)|live electrical test)\b", content, re.I)
            qualified = re.search(r"\b(qualified personnel|qualified technician|qualified electrician|authorized electrical personnel)\b", content, re.I)
            if electrical and not qualified:
                content = f"Qualified personnel only: {content}"
        elif heading == "Confidence / Uncertainty":
            content = _limit_sentences(content, 2)
        elif heading == "Safety Note":
            content = _limit_sentences(content, 1)
        blocks.append(f"### {heading}\n\n{content}")
    return "\n\n".join(blocks)


def build_context_aware_prompt(question: str, manual: list[RetrievalResult], machine_state: dict[str, Any], incidents: list[IncidentScore], history: list[dict] | None = None) -> str:
    if not question.strip():
        raise ValueError("Operator question cannot be empty")
    manual_text = "\n\n".join(f"[Section {r.chunk.section_id}: {r.chunk.section_title}{f'; Alarm {r.chunk.alarm_code}' if r.chunk.alarm_code else ''}]\n{r.chunk.text}" for r in manual) or "No relevant manual evidence was retrieved."
    incident_text = "\n\n".join(
        f"[{('Validated operator-feedback case' if item.incident.get('source') == 'operator_feedback' else 'Original historical incident')} {item.incident['incident_id']}; alarm={item.incident['alarm_code']}; validated={item.incident['validated']}; relevance={item.total_score:.3f}]\nSymptoms: {item.incident['symptoms']}\nHistorical state: {json.dumps(item.incident['relevant_machine_state'], sort_keys=True)}\nConfirmed historical root cause: {item.incident['confirmed_root_cause']}\nHistorical action/outcome: {item.incident['action_taken']} / {item.incident['outcome']}"
        for item in incidents
    ) or "No sufficiently relevant historical incident was retrieved."
    conversation = prompt_history(history or [], CONTEXT_MODE)
    return f"{CONTEXT_RULES}\nFeedback-derived cases are operator-validated case history, not manufacturer documentation. Keep original incidents and validated operator-feedback cases visibly distinct.\n\nPRIOR CONTEXT-AWARE CONVERSATION (for reference resolution only; generated answers are not evidence):\n{conversation}\n\nCURRENT OPERATOR QUESTION:\n{question.strip()}\n\nNEWLY RETRIEVED MANUAL EVIDENCE:\n{manual_text}\n\nCURRENT OBSERVED MACHINE STATE (synthetic scenario):\n{json.dumps(machine_state, indent=2, sort_keys=True)}\n\nNEWLY RETRIEVED HISTORICAL EVIDENCE:\n{incident_text}\n\nResolve pronouns and follow-ups using only this Context-Aware conversation. Re-evaluate every answer from the current state and newly retrieved evidence; do not trust a prior generated answer as fact. Preserve the fact/observation/history/hypothesis distinctions."


@dataclass(frozen=True)
class ContextAwareResponse:
    answer: str
    manual_evidence: list[RetrievalResult]
    incident_evidence: list[IncidentScore]
    machine_state: dict[str, Any]
    prompt: str
    raw_answer: str


class ContextAwareAssistant:
    def __init__(self, manual_retriever, incident_retriever, llm: LLMProvider, manual_top_k: int = 4, incident_top_k: int = 3) -> None:
        self.manual_retriever = manual_retriever
        self.incident_retriever = incident_retriever
        self.llm = llm
        self.manual_top_k = manual_top_k
        self.incident_top_k = incident_top_k

    def ask(self, question: str, machine_state: dict[str, Any], history: list[dict] | None = None) -> ContextAwareResponse:
        safe_history = history or []
        expanded_query = retrieval_query(question, safe_history, CONTEXT_MODE)
        manual = self.manual_retriever.search(expanded_query, top_k=self.manual_top_k)
        incidents = self.incident_retriever.search(expanded_query, machine_state, top_k=self.incident_top_k)
        prompt = build_context_aware_prompt(question, manual, machine_state, incidents, safe_history)
        raw_answer = self.llm.generate(prompt)
        logger.debug("Raw Context-Aware model response:\n%s", raw_answer)
        answer = ensure_context_response_structure(raw_answer, machine_state)
        logger.debug("Structured Context-Aware response:\n%s", answer)
        return ContextAwareResponse(answer, manual, incidents, dict(machine_state), prompt, raw_answer)


@dataclass(frozen=True)
class ModeComparison:
    manual_only: Any
    context_aware: ContextAwareResponse


def compare_modes(question: str, machine_state: dict[str, Any], manual_assistant, context_assistant: ContextAwareAssistant) -> ModeComparison:
    """Run the identical question through strictly separated assistant modes."""
    return ModeComparison(manual_assistant.ask(question), context_assistant.ask(question, machine_state))
