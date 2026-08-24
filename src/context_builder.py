"""Construct strict Manual-Only prompts from retrieved evidence."""

from __future__ import annotations

from .models import RetrievalResult
from .conversation import MANUAL_MODE, prompt_history


SYSTEM_RULES = """You are MachineAware AI in Manual-Only RAG mode, a research decision-support assistant.
Use ONLY the supplied technical-manual evidence. Do not use or invent current machine state, sensor values, historical incidents, diagnoses, procedures, or citations.
The operator question is the ONLY source of current observed facts. Retrieved manual chunks are reference material, not observations of the current machine. A retrieved alarm definition does not mean that alarm is active. Never say or imply that an alarm is active unless the operator explicitly included that alarm code in the question. Never convert an example, possible cause, diagnostic condition, or alarm description from the manual into a current machine fact.
In "Situation / interpretation", first state only the facts explicitly supplied by the operator, then label manual-derived explanations as documented possibilities. For a generic startup question with no alarm or state details, say that several startup conditions could be responsible and request the active alarm plus relevant guard, emergency-stop, sensor, axis, drive, network, job, and reset observations needed to narrow the diagnosis.
Clearly distinguish documented facts from hypotheses or uncertainty. When the manual supports several causes, present them as possibilities. Do not call any cause "likely", "most likely", "probable", or otherwise rank it unless the supplied manual evidence explicitly supports that ranking. If the evidence cannot distinguish among causes, say so and ask for the specific observation needed.
Never provide machine-control commands, PLC instructions, interlock overrides, safety bypasses, or advice to defeat protective systems. Refuse bypass requests and recommend safe inspection by qualified personnel.
Use exactly these headings:
Situation / interpretation
Evidence from documentation
Suggested next diagnostic check
Confidence or uncertainty
Safety note when relevant"""


def build_manual_only_prompt(question: str, results: list[RetrievalResult], history: list[dict] | None = None) -> str:
    if not question.strip():
        raise ValueError("Operator question cannot be empty")
    if results:
        evidence = "\n\n".join(
            f"[Section {r.chunk.section_id}: {r.chunk.section_title}"
            f"{f'; Alarm {r.chunk.alarm_code}' if r.chunk.alarm_code else ''}]\n{r.chunk.text}"
            for r in results
        )
    else:
        evidence = "No relevant manual evidence was retrieved."
    conversation = prompt_history(history or [], MANUAL_MODE)
    return f"{SYSTEM_RULES}\n\nPRIOR MANUAL-ONLY CONVERSATION (for reference resolution only; it is not evidence):\n{conversation}\n\nCURRENT OPERATOR QUESTION:\n{question.strip()}\n\nNEWLY RETRIEVED MANUAL EVIDENCE:\n{evidence}\n\nResolve follow-up references from the prior Manual-Only conversation, but ground every new answer in the newly retrieved documentation. Answer using only this mode's conversation and manual evidence."


def enforce_manual_only_grounding(question: str, answer: str) -> str:
    """Replace answers that turn retrieved reference material into current facts."""
    question_upper = question.upper()
    answer_upper = answer.upper()
    identifiers = set(__import__("re").findall(r"\b(?:[A-Z]+_[A-Z]\d{2}|[A-Z]\d{1,3})\b", answer_upper))
    unprovided = {identifier for identifier in identifiers if identifier not in question_upper}
    current_claim_patterns = (
        r"\b(?:IS|WAS|REMAINS|APPEARS)\s+ACTIVE\b",
        r"\b(?:ACTIVE|CURRENT)\s+ALARM\b",
        r"\bMACHINE\s+(?:IS|WAS)\b",
        r"\bSENSOR\s+[A-Z]\d+\s+(?:IS|WAS)\b",
        r"\b(?:DOOR|DRIVE|NETWORK|AXIS)\s+(?:IS|WAS)\b",
        r"\bBECAUSE\b[^.\n]*(?:ALARM|[A-Z]+_[A-Z]\d{2})",
    )
    re_module = __import__("re")
    if unprovided and any(re_module.search(pattern, answer_upper) for pattern in current_claim_patterns):
        return _generic_startup_fallback()
    return answer


def _generic_startup_fallback() -> str:
    return """Situation / interpretation
The only current fact provided is that the machine will not start. No active alarm or current machine-state observations were supplied, so the immediate cause cannot be identified from the manual alone.

Evidence from documentation
The manual documents several possible startup blockers, including safety interlocks or emergency-stop status, axis or drive readiness, network communication, material detection, job validation, operating mode, and a pending safety reset. These are possibilities, not observations of the current machine.

Suggested next diagnostic check
Provide the active alarm code and the displayed guard, emergency-stop, sensor, axis, drive, network, job-validation, operating-mode, and safety-reset states so the documented possibilities can be narrowed safely.

Confidence or uncertainty
Low. Available evidence is insufficient to rank a current cause.

Safety note when relevant
Do not bypass an interlock, PLC condition, emergency stop, or other protective mechanism."""
