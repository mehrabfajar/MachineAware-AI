"""Run one question through Manual-Only and Context-Aware RAG."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.assistant import ManualOnlyAssistant
from src.config import EMBEDDING_MODEL, INCIDENTS_PATH, MACHINE_STATES_PATH, OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_TIMEOUT, VECTOR_INDEX_DIR
from src.context_aware import ContextAwareAssistant, compare_modes
from src.embeddings import SentenceTransformerEmbedder
from src.incident_retrieval import IncidentRetriever, load_incidents
from src.llm import OllamaProvider
from src.machine_state import get_machine_state, load_machine_states
from src.retrieval import ManualFaissIndex


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario_id", nargs="?", default="MS-002")
    parser.add_argument("question", nargs="?", default="Why won't the machine start?")
    args = parser.parse_args()
    embedder = SentenceTransformerEmbedder(EMBEDDING_MODEL)
    manual_index = ManualFaissIndex(embedder)
    manual_index.load(VECTOR_INDEX_DIR)
    incidents = IncidentRetriever(load_incidents(INCIDENTS_PATH), embedder)
    state = get_machine_state(load_machine_states(MACHINE_STATES_PATH), args.scenario_id)
    llm = OllamaProvider(OLLAMA_MODEL, OLLAMA_BASE_URL, OLLAMA_TIMEOUT)
    comparison = compare_modes(
        args.question,
        state,
        ManualOnlyAssistant(manual_index, llm),
        ContextAwareAssistant(manual_index, incidents, llm),
    )
    print("=== MANUAL-ONLY RAG ===")
    print(comparison.manual_only.answer)
    print("\n=== CONTEXT-AWARE RAG ===")
    print(comparison.context_aware.answer)
    print("\nRetrieved incidents:")
    for item in comparison.context_aware.incident_evidence:
        print(f"- {item.incident['incident_id']} score={item.total_score:.3f} validated={item.incident['validated']}")


if __name__ == "__main__":
    main()
