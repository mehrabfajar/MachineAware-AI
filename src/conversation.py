"""Session-scoped conversation helpers with explicit mode isolation."""

from __future__ import annotations

from typing import Any, MutableMapping


MANUAL_MODE = "manual"
CONTEXT_MODE = "context"


def ensure_conversation_state(state: MutableMapping[str, Any]) -> None:
    state.setdefault("manual_history", [])
    state.setdefault("context_history", [])
    state.setdefault("context_scenario_id", None)


def history_key(mode: str) -> str:
    if mode == MANUAL_MODE:
        return "manual_history"
    if mode == CONTEXT_MODE:
        return "context_history"
    raise ValueError(f"Unknown conversation mode: {mode}")


def append_turn(state: MutableMapping[str, Any], mode: str, role: str, content: str, **metadata: Any) -> None:
    ensure_conversation_state(state)
    if role not in {"user", "assistant"}:
        raise ValueError(f"Unsupported conversation role: {role}")
    turn = {"mode": mode, "role": role, "content": content.strip(), **metadata}
    state[history_key(mode)].append(turn)


def prompt_history(history: list[dict[str, Any]], mode: str, max_turns: int = 4, max_chars_per_turn: int = 1200) -> str:
    """Return text-only turns for one mode; metadata and other modes are excluded."""
    safe = [turn for turn in history if turn.get("mode") == mode and turn.get("role") in {"user", "assistant"} and str(turn.get("content", "")).strip()]
    lines = [f"{turn['role'].upper()}: {str(turn['content']).strip()[:max_chars_per_turn]}" for turn in safe[-max_turns:]]
    return "\n".join(lines) if lines else "No previous turns in this mode."


def retrieval_query(question: str, history: list[dict[str, Any]], mode: str, previous_user_turns: int = 2) -> str:
    """Expand follow-ups with prior user wording while excluding generated answers."""
    prior = [str(turn["content"]).strip() for turn in history if turn.get("mode") == mode and turn.get("role") == "user" and str(turn.get("content", "")).strip()]
    context = prior[-previous_user_turns:]
    return "\n".join(context + [question.strip()])


def clear_conversation(state: MutableMapping[str, Any], mode: str | None = None) -> None:
    ensure_conversation_state(state)
    if mode is None:
        state["manual_history"] = []
        state["context_history"] = []
        state["context_scenario_id"] = None
    else:
        state[history_key(mode)] = []


def bind_context_scenario(state: MutableMapping[str, Any], scenario_id: str) -> bool:
    """Bind contextual memory to one scenario; clear it when the scenario changes."""
    ensure_conversation_state(state)
    previous = state.get("context_scenario_id")
    changed = previous not in (None, scenario_id)
    if changed:
        state["context_history"] = []
    state["context_scenario_id"] = scenario_id
    return changed
