"""Central configuration for the local Manual-Only RAG baseline."""

from __future__ import annotations

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANUAL_PATH = ROOT / "data/manual/synthetic_machine_manual.md"
MACHINE_STATES_PATH = ROOT / "data/machine_states/scenarios.json"
INCIDENTS_PATH = ROOT / "data/incidents/incidents.json"
VECTOR_INDEX_DIR = ROOT / "storage/vector_index"
FEEDBACK_DB_PATH = ROOT / "storage/feedback.db"
EMBEDDING_MODEL = os.getenv("MACHINEAWARE_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
OLLAMA_MODEL = os.getenv("MACHINEAWARE_OLLAMA_MODEL", "qwen2.5:1.5b")
OLLAMA_BASE_URL = os.getenv("MACHINEAWARE_OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_TIMEOUT = float(os.getenv("MACHINEAWARE_OLLAMA_TIMEOUT", "600"))
OLLAMA_NUM_PREDICT = int(os.getenv("MACHINEAWARE_OLLAMA_NUM_PREDICT", "512"))
OLLAMA_NUM_CTX = int(os.getenv("MACHINEAWARE_OLLAMA_NUM_CTX", "4096"))
DEFAULT_TOP_K = 4
