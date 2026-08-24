"""Shared typed records used by ingestion, retrieval, and generation."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class ManualSection:
    section_id: str
    title: str
    text: str


@dataclass(frozen=True)
class ManualChunk:
    chunk_id: str
    section_id: str
    section_title: str
    text: str
    alarm_code: str | None = None
    chunk_type: str = "section"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ManualChunk":
        return cls(**value)


@dataclass(frozen=True)
class RetrievalResult:
    chunk: ManualChunk
    score: float

