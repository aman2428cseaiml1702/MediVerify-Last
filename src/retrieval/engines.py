"""Initialize the curated and live retrieval engines on demand."""

from src.config import PROJECT_ROOT
from .rag_engine import ExternalHealthcareRAGEngine, HealthcareRAGEngine


DATASET_PATH = str(PROJECT_ROOT / "data" / "evidence_dataset.csv")

_rag_engine = None
_live_rag_engine = None


def get_rag_engine():
    global _rag_engine
    if _rag_engine is None:
        print("Initializing Multilingual RAG Engine...")
        _rag_engine = HealthcareRAGEngine(csv_path=DATASET_PATH)
        print("RAG Engine ready.")
    return _rag_engine


def get_live_rag_engine():
    """Creates the external-only live RAG engine without opening the local dataset."""
    global _live_rag_engine
    if _live_rag_engine is None:
        print("Initializing external-only Live RAG Engine...")
        _live_rag_engine = ExternalHealthcareRAGEngine()
    return _live_rag_engine
