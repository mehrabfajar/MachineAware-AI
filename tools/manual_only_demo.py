"""Command-line smoke test for the Manual-Only RAG baseline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.assistant import ManualOnlyAssistant
from src.config import DEFAULT_TOP_K, EMBEDDING_MODEL, MANUAL_PATH, OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT, VECTOR_INDEX_DIR
from src.embeddings import SentenceTransformerEmbedder
from src.ingestion import ingest_manual
from src.llm import OllamaProvider
from src.retrieval import ManualFaissIndex


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="?", default="Why won't the machine start with the safety door closed?")
    args = parser.parse_args()
    embedder = SentenceTransformerEmbedder(EMBEDDING_MODEL)
    index = ManualFaissIndex(embedder)
    if (VECTOR_INDEX_DIR / "manual.faiss").exists():
        index.load(VECTOR_INDEX_DIR)
    else:
        index.build(ingest_manual(MANUAL_PATH))
        index.save(VECTOR_INDEX_DIR)
    assistant = ManualOnlyAssistant(index, OllamaProvider(OLLAMA_MODEL, OLLAMA_BASE_URL, OLLAMA_TIMEOUT), DEFAULT_TOP_K)
    response = assistant.ask(args.question)
    print(response.answer)
    print("\nEvidence:")
    for item in response.evidence:
        alarm = f" / {item.chunk.alarm_code}" if item.chunk.alarm_code else ""
        print(f"- Section {item.chunk.section_id}: {item.chunk.section_title}{alarm} (score={item.score:.3f})")


if __name__ == "__main__":
    main()
