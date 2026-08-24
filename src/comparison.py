"""Comparison-run state helpers that bind every result to its exact inputs."""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any, Callable, MutableMapping
from uuid import uuid4


RESULT_KEY = "comparison_result"
FEEDBACK_KEY = "comparison_feedback_turns"


def clear_comparison_result(state: MutableMapping[str, Any]) -> None:
    """Remove both displayed outputs and their associated feedback controls."""
    state.pop(RESULT_KEY, None)
    state.pop(FEEDBACK_KEY, None)
    state.pop("comparison_output", None)  # Remove legacy unbound results.


def clear_stale_comparison_result(state: MutableMapping[str, Any], scenario_id: str, question: str) -> bool:
    """Clear a stored comparison when the currently selected inputs differ."""
    state.pop("comparison_output", None)
    result = state.get(RESULT_KEY)
    if result is None:
        return False
    matches = result.get("scenario_id") == scenario_id and result.get("question") == question.strip()
    if not matches:
        clear_comparison_result(state)
        return True
    return False


def make_comparison_result(scenario_id: str, question: str, outputs: dict[str, Any]) -> dict[str, Any]:
    """Create a traceable result record for one exact input pair."""
    return {
        "scenario_id": scenario_id,
        "question": question.strip(),
        "run_id": uuid4().hex,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "outputs": outputs,
    }


def execute_comparison(
    manual_assistant: Any,
    context_assistant: Any,
    scenario_id: str,
    question: str,
    machine_state: dict[str, Any],
    error_formatter: Callable[[Exception], str] = str,
) -> dict[str, Any]:
    """Run both isolated modes and return one input-bound comparison record."""
    normalized_question = question.strip()
    if not normalized_question:
        raise ValueError("Enter a question first.")
    if machine_state.get("scenario_id") != scenario_id:
        raise ValueError(f"Selected state does not match comparison scenario {scenario_id}.")

    outputs: dict[str, Any] = {}
    try:
        started = time.perf_counter()
        outputs["manual"] = (manual_assistant.ask(normalized_question, []), time.perf_counter() - started)
    except Exception as exc:
        outputs["manual_error"] = error_formatter(exc)

    try:
        started = time.perf_counter()
        outputs["context"] = (context_assistant.ask(normalized_question, machine_state, []), time.perf_counter() - started)
    except Exception as exc:
        outputs["context_error"] = error_formatter(exc)

    return make_comparison_result(scenario_id, normalized_question, outputs)
