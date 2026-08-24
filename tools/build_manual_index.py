"""Build and persist the production FAISS manual index."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import EMBEDDING_MODEL, MANUAL_PATH, VECTOR_INDEX_DIR
from src.embeddings import SentenceTransformerEmbedder
from src.ingestion import ingest_manual
from src.retrieval import ManualFaissIndex


def main() -> None:
    chunks = ingest_manual(MANUAL_PATH)
    embedder = SentenceTransformerEmbedder(EMBEDDING_MODEL)
    index = ManualFaissIndex(embedder)
    index.build(chunks)
    index.save(VECTOR_INDEX_DIR)
    print(f"Indexed {len(chunks)} chunks with {EMBEDDING_MODEL} into {VECTOR_INDEX_DIR}")


if __name__ == "__main__":
    main()
