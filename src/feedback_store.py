"""Local, transparent feedback and validated-case persistence."""

from __future__ import annotations

from datetime import datetime, timezone
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3
from typing import Any, Iterator
from uuid import uuid4


VALID_RATINGS = {"useful", "not_useful"}
UNSAFE_PATTERN = re.compile(
    r"\b(?:bypass\w*|disabl\w*|defeat\w*|overrid\w*)\b.{0,50}\b(?:interlock|safety|protective|plc|e-?stop|emergency stop)\b|"
    r"\b(?:interlock|safety|protective|plc|e-?stop|emergency stop)\b.{0,50}\b(?:bypass\w*|disabl\w*|defeat\w*|overrid\w*)\b",
    re.IGNORECASE,
)
ALARM_PATTERN = re.compile(r"\b[A-Z]+_[A-Z]\d{2}\b")


class FeedbackValidationError(ValueError):
    pass


class FeedbackStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS feedback (
                    feedback_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    assistant_mode TEXT NOT NULL CHECK (assistant_mode IN ('manual', 'context')),
                    operator_question TEXT NOT NULL,
                    selected_scenario TEXT,
                    current_machine_state TEXT,
                    assistant_answer TEXT NOT NULL,
                    retrieved_manual_evidence TEXT NOT NULL,
                    retrieved_historical_incidents TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    response_latency REAL NOT NULL,
                    rating TEXT NOT NULL CHECK (rating IN ('useful', 'not_useful')),
                    feedback_reason TEXT,
                    comment TEXT,
                    validation_status INTEGER NOT NULL DEFAULT 0 CHECK (validation_status IN (0, 1))
                );
                CREATE TABLE IF NOT EXISTS validated_cases (
                    case_id TEXT PRIMARY KEY,
                    feedback_id TEXT NOT NULL UNIQUE REFERENCES feedback(feedback_id),
                    timestamp TEXT NOT NULL,
                    source TEXT NOT NULL CHECK (source = 'operator_feedback'),
                    alarm_code TEXT NOT NULL,
                    relevant_machine_state TEXT NOT NULL,
                    symptoms TEXT NOT NULL,
                    confirmed_root_cause TEXT NOT NULL,
                    action_taken TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    operator_notes TEXT NOT NULL,
                    validated INTEGER NOT NULL CHECK (validated = 1)
                );
            """)

    def add_feedback(self, record: dict[str, Any]) -> str:
        rating = record.get("rating")
        if rating not in VALID_RATINGS:
            raise ValueError("Feedback rating must be 'useful' or 'not_useful'.")
        feedback_id = record.get("feedback_id") or f"FB-{uuid4().hex[:12].upper()}"
        values = (
            feedback_id,
            record.get("timestamp") or _now(),
            str(record["session_id"]),
            str(record["assistant_mode"]),
            str(record["operator_question"]).strip(),
            record.get("selected_scenario"),
            _json(record.get("current_machine_state")),
            str(record["assistant_answer"]).strip(),
            _json(record.get("retrieved_manual_evidence", [])),
            _json(record.get("retrieved_historical_incidents", [])),
            str(record["model_name"]),
            float(record.get("response_latency", 0.0)),
            rating,
            record.get("feedback_reason") or None,
            record.get("comment") or None,
        )
        with self._connect() as db:
            db.execute("""INSERT INTO feedback (
                feedback_id,timestamp,session_id,assistant_mode,operator_question,selected_scenario,
                current_machine_state,assistant_answer,retrieved_manual_evidence,retrieved_historical_incidents,
                model_name,response_latency,rating,feedback_reason,comment
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", values)
        return feedback_id

    def get_feedback(self, feedback_id: str) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM feedback WHERE feedback_id = ?", (feedback_id,)).fetchone()
        return _feedback_row(row) if row else None

    def list_feedback(self, mode: str | None = None, rating: str | None = None, validated: bool | None = None) -> list[dict[str, Any]]:
        clauses, values = [], []
        if mode:
            clauses.append("assistant_mode = ?"); values.append(mode)
        if rating:
            clauses.append("rating = ?"); values.append(rating)
        if validated is not None:
            clauses.append("validation_status = ?"); values.append(int(validated))
        query = "SELECT * FROM feedback" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY timestamp DESC"
        with self._connect() as db:
            rows = db.execute(query, values).fetchall()
        return [_feedback_row(row) for row in rows]

    def validate_case(self, feedback_id: str, confirmed_root_cause: str, action_taken: str, outcome: str, operator_note: str = "") -> str:
        required = {"confirmed root cause": confirmed_root_cause, "action taken": action_taken, "outcome": outcome}
        missing = [name for name, value in required.items() if not value.strip()]
        if missing:
            raise FeedbackValidationError(f"Validation requires: {', '.join(missing)}.")
        if UNSAFE_PATTERN.search(f"{confirmed_root_cause}\n{action_taken}"):
            raise FeedbackValidationError("Unsafe cases involving bypassed or defeated protective systems cannot enter retrieval memory.")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            feedback = db.execute("SELECT * FROM feedback WHERE feedback_id = ?", (feedback_id,)).fetchone()
            if not feedback:
                raise FeedbackValidationError("Feedback record was not found.")
            if feedback["validation_status"]:
                existing = db.execute("SELECT case_id FROM validated_cases WHERE feedback_id = ?", (feedback_id,)).fetchone()
                return str(existing["case_id"])
            state = json.loads(feedback["current_machine_state"] or "null") or {}
            alarm = state.get("active_alarm") or _alarm_from_text(feedback["operator_question"]) or "UNSPECIFIED"
            last = db.execute("SELECT case_id FROM validated_cases ORDER BY CAST(SUBSTR(case_id, 8) AS INTEGER) DESC LIMIT 1").fetchone()
            sequence = int(str(last["case_id"]).split("-")[-1]) + 1 if last else 1
            case_id = f"FB-INC-{sequence:03d}"
            db.execute("""INSERT INTO validated_cases (
                case_id,feedback_id,timestamp,source,alarm_code,relevant_machine_state,symptoms,
                confirmed_root_cause,action_taken,outcome,operator_notes,validated
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,1)""", (
                case_id, feedback_id, _now(), "operator_feedback", alarm, _json(state),
                feedback["operator_question"], confirmed_root_cause.strip(), action_taken.strip(),
                outcome.strip(), operator_note.strip(),
            ))
            db.execute("UPDATE feedback SET validation_status = 1 WHERE feedback_id = ?", (feedback_id,))
        return case_id

    def list_validated_cases(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM validated_cases ORDER BY timestamp DESC").fetchall()
        return [{
            "incident_id": row["case_id"], "feedback_id": row["feedback_id"], "timestamp": row["timestamp"],
            "source": row["source"], "alarm_code": row["alarm_code"],
            "relevant_machine_state": json.loads(row["relevant_machine_state"]), "symptoms": row["symptoms"],
            "confirmed_root_cause": row["confirmed_root_cause"], "action_taken": row["action_taken"],
            "outcome": row["outcome"], "operator_notes": row["operator_notes"], "validated": True,
        } for row in rows]


def _feedback_row(row: sqlite3.Row) -> dict[str, Any]:
    value = dict(row)
    for key in ("current_machine_state", "retrieved_manual_evidence", "retrieved_historical_incidents"):
        value[key] = json.loads(value[key]) if value[key] else None
    value["validation_status"] = bool(value["validation_status"])
    return value


def _json(value: Any) -> str:
    return json.dumps(value, sort_keys=True) if value is not None else "null"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _alarm_from_text(text: str) -> str | None:
    match = ALARM_PATTERN.search(text.upper())
    return match.group(0) if match else None
