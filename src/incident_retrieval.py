"""Transparent hybrid ranking for synthetic historical incidents."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

from .embeddings import Embedder


WEIGHTS = {"alarm_match": 0.30, "state_similarity": 0.25, "symptom_similarity": 0.15, "semantic_similarity": 0.20, "validation": 0.10}
STATE_KEYS = ("safety_door_closed", "emergency_stop", "sensor_S12", "sensor_S08", "material_present", "axis_x_ready", "axis_y_ready", "drive_ready", "network_status", "machine_mode", "job_validated", "safety_reset_required")


@dataclass(frozen=True)
class IncidentScore:
    incident: dict[str, Any]
    total_score: float
    alarm_match: float
    state_similarity: float
    symptom_similarity: float
    semantic_similarity: float
    validation_score: float


def load_incidents(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    required = {"incident_id", "alarm_code", "symptoms", "relevant_machine_state", "confirmed_root_cause", "action_taken", "outcome", "operator_notes", "validated"}
    if not isinstance(payload, list):
        raise ValueError("Incident dataset must be a JSON list")
    for item in payload:
        missing = required - set(item)
        if missing:
            raise ValueError(f"Incident {item.get('incident_id', '<unknown>')} is missing fields: {sorted(missing)}")
        if not isinstance(item["validated"], bool):
            raise ValueError(f"Incident {item['incident_id']} has a non-Boolean validated value")
    return payload


class IncidentRetriever:
    def __init__(self, incidents: Sequence[dict[str, Any]], embedder: Embedder, validated_case_loader: Callable[[], Sequence[dict[str, Any]]] | None = None) -> None:
        self.original_incidents = list(incidents)
        self.validated_case_loader = validated_case_loader
        self.embedder = embedder
        self.incidents: list[dict[str, Any]] = []
        self._signature: tuple[str, ...] = ()
        self._refresh_incidents()

    def _refresh_incidents(self) -> None:
        feedback_cases = list(self.validated_case_loader()) if self.validated_case_loader else []
        feedback_cases = [item for item in feedback_cases if item.get("validated") is True and item.get("source") == "operator_feedback"]
        incidents = self.original_incidents + feedback_cases
        signature = tuple(f"{item['incident_id']}:{item.get('timestamp', '')}" for item in incidents)
        if signature == self._signature:
            return
        self.incidents = incidents
        texts = [_incident_semantic_text(item) for item in self.incidents]
        self._vectors = self.embedder.encode(texts) if texts else np.empty((0, self.embedder.dimension), dtype="float32")
        self._signature = signature

    def search(self, question: str, machine_state: dict[str, Any], top_k: int = 3, minimum_score: float = 0.24) -> list[IncidentScore]:
        self._refresh_incidents()
        if not question.strip() or not self.incidents:
            return []
        query_text = _query_semantic_text(question, machine_state)
        query_vector = self.embedder.encode([query_text])[0]
        query_terms = _terms(question)
        ranked: list[IncidentScore] = []
        for index, incident in enumerate(self.incidents):
            alarm = float(bool(machine_state.get("active_alarm")) and machine_state.get("active_alarm") == incident["alarm_code"])
            state = state_similarity(machine_state, incident.get("relevant_machine_state", {}))
            symptoms = _jaccard(query_terms | _state_terms(machine_state), _terms(incident["symptoms"]) | _state_terms(incident.get("relevant_machine_state", {})))
            semantic = max(0.0, min(1.0, float(np.dot(query_vector, self._vectors[index]))))
            validation = 1.0 if incident["validated"] else 0.0
            total = WEIGHTS["alarm_match"] * alarm + WEIGHTS["state_similarity"] * state + WEIGHTS["symptom_similarity"] * symptoms + WEIGHTS["semantic_similarity"] * semantic + WEIGHTS["validation"] * validation
            if total >= minimum_score:
                ranked.append(IncidentScore(incident, total, alarm, state, symptoms, semantic, validation))
        return sorted(ranked, key=lambda item: item.total_score, reverse=True)[:max(0, min(top_k, 3))]


def state_similarity(current: dict[str, Any], historical: dict[str, Any]) -> float:
    comparable = [key for key in STATE_KEYS if key in current and key in historical]
    if not comparable:
        return 0.0
    return sum(current[key] == historical[key] for key in comparable) / len(comparable)


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_-]+", text.lower())) - {"the", "a", "an", "is", "are", "and", "but", "with", "why", "what"}


def _state_terms(state: dict[str, Any]) -> set[str]:
    return {f"{key}:{str(state[key]).lower()}" for key in STATE_KEYS if key in state}


def _jaccard(left: set[str], right: set[str]) -> float:
    return len(left & right) / len(left | right) if left or right else 0.0


def _incident_semantic_text(incident: dict[str, Any]) -> str:
    return f"Alarm {incident['alarm_code']}. Symptoms: {incident['symptoms']}. State: {json.dumps(incident.get('relevant_machine_state', {}), sort_keys=True)}. Root cause: {incident['confirmed_root_cause']}."


def _query_semantic_text(question: str, state: dict[str, Any]) -> str:
    return f"Question: {question}. Active alarm: {state.get('active_alarm')}. State: {json.dumps({k: state.get(k) for k in STATE_KEYS}, sort_keys=True)}"
