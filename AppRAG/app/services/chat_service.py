import sys, time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.rag_service import RAGService
from app.services.history_service import HistoryService

#Handles user RAG questions and persists Q&A history.
class ChatService:
    def __init__(self, rag_service: RAGService, history_service: HistoryService):
        self.rag_service = rag_service
        self.history_service = history_service

    def _ask_once(self, question: str) -> dict[str, Any]:
        clean_question = question.strip()
        if not clean_question:
            raise ValueError("Question cannot be empty.")

        result = self.rag_service.query(clean_question)
        answer = result["answer"]
        sources = result["sources"]

        self.history_service.record_interaction(question=clean_question, answer=answer, sources=sources)
        return {
            "question": clean_question,
            "answer": answer,
            "sources": sources,
        }

    def _ask_with_retry(self, question: str, retries: int = 3, base_delay: float = 1.5):
        last_exc = None
        for attempt in range(retries):
            try:
                return self._ask_once(question)
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                if ("503" in msg or "UNAVAILABLE" in msg) and attempt < retries - 1:
                    time.sleep(base_delay * (attempt + 1))
                    continue
                raise
        if last_exc is not None:
            raise last_exc
        raise RuntimeError("Falha inesperada ao consultar o modelo...")