"""Persistent FAISS cosine-similarity index for manual chunks."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Sequence

import numpy as np

from .embeddings import Embedder
from .models import ManualChunk, RetrievalResult


def _faiss():
    try:
        import faiss
        return faiss
    except ImportError as exc:
        raise RuntimeError("faiss-cpu is not installed; run pip install -r requirements.txt") from exc


class ManualFaissIndex:
    """FAISS IndexFlatIP paired with persisted chunk metadata."""

    def __init__(self, embedder: Embedder) -> None:
        self.embedder = embedder
        self.index = None
        self.chunks: list[ManualChunk] = []

    def build(self, chunks: Sequence[ManualChunk]) -> None:
        if not chunks:
            raise ValueError("Cannot build an index without chunks")
        vectors = self.embedder.encode([_embedding_text(chunk) for chunk in chunks])
        if vectors.shape != (len(chunks), self.embedder.dimension):
            raise ValueError("Embedder returned an unexpected vector shape")
        self.index = _faiss().IndexFlatIP(self.embedder.dimension)
        self.index.add(np.ascontiguousarray(vectors, dtype="float32"))
        self.chunks = list(chunks)

    def save(self, directory: Path) -> None:
        if self.index is None:
            raise RuntimeError("Index has not been built")
        directory.mkdir(parents=True, exist_ok=True)
        _faiss().write_index(self.index, str(directory / "manual.faiss"))
        metadata = {"dimension": self.embedder.dimension, "chunks": [c.to_dict() for c in self.chunks]}
        (directory / "manual_chunks.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    def load(self, directory: Path) -> None:
        metadata_path = directory / "manual_chunks.json"
        index_path = directory / "manual.faiss"
        if not metadata_path.exists() or not index_path.exists():
            raise FileNotFoundError(f"Persisted manual index not found in {directory}")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata["dimension"] != self.embedder.dimension:
            raise ValueError("Persisted index dimension does not match the configured embedder")
        self.chunks = [ManualChunk.from_dict(item) for item in metadata["chunks"]]
        self.index = _faiss().read_index(str(index_path))

    def search(self, question: str, top_k: int = 4, minimum_score: float = 0.15) -> list[RetrievalResult]:
        query = question.strip()
        if not query or self.index is None or not self.chunks:
            return []
        vector = self.embedder.encode([query])
        candidate_count = min(max(top_k * 4, 12), len(self.chunks))
        scores, indices = self.index.search(np.ascontiguousarray(vector, dtype="float32"), candidate_count)
        identifiers = _query_identifiers(query)
        ranked: list[RetrievalResult] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            chunk = self.chunks[int(idx)]
            boosted = float(score) + _identifier_boost(identifiers, chunk)
            if boosted >= minimum_score:
                ranked.append(RetrievalResult(chunk, boosted))
        return sorted(ranked, key=lambda item: item.score, reverse=True)[:top_k]


def _embedding_text(chunk: ManualChunk) -> str:
    alarm = f" Alarm {chunk.alarm_code}." if chunk.alarm_code else ""
    return f"Section {chunk.section_id}: {chunk.section_title}.{alarm}\n{chunk.text}"


def _query_identifiers(query: str) -> set[str]:
    """Extract explicit alarm/component identifiers without replacing semantic search."""
    return set(re.findall(r"\b(?:[A-Z]+_[A-Z]\d{2}|[A-Z]\d{1,3})\b", query.upper()))


def _identifier_boost(identifiers: set[str], chunk: ManualChunk) -> float:
    if not identifiers:
        return 0.0
    searchable = f"{chunk.alarm_code or ''} {chunk.section_title} {chunk.text}".upper()
    matches = sum(bool(re.search(rf"\b{re.escape(identifier)}\b", searchable)) for identifier in identifiers)
    return min(0.35, 0.20 * matches)
