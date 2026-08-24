"""Manual-Only RAG orchestration."""

from __future__ import annotations

from dataclasses import dataclass

from .context_builder import build_manual_only_prompt, enforce_manual_only_grounding
from .conversation import MANUAL_MODE, retrieval_query
from .llm import LLMProvider
from .models import RetrievalResult


@dataclass(frozen=True)
class ManualOnlyResponse:
    answer: str
    evidence: list[RetrievalResult]
    prompt: str


class ManualOnlyAssistant:
    def __init__(self, retriever, llm: LLMProvider, top_k: int = 4) -> None:
        self.retriever = retriever
        self.llm = llm
        self.top_k = top_k

    def ask(self, question: str, history: list[dict] | None = None) -> ManualOnlyResponse:
        if not question.strip():
            raise ValueError("Operator question cannot be empty")
        safe_history = history or []
        evidence = self.retriever.search(retrieval_query(question, safe_history, MANUAL_MODE), top_k=self.top_k)
        prompt = build_manual_only_prompt(question, evidence, safe_history)
        answer = enforce_manual_only_grounding(question, self.llm.generate(prompt))
        return ManualOnlyResponse(answer, evidence, prompt)
