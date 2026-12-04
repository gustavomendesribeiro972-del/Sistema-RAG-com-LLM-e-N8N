import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import DEFAULT_TOP_K
from app.core.embedding_service import EmbeddingService
from app.database.redis_client_vectors import RedisVectorStore
from app.integrations.google_ai_client import GoogleAIClient

#Retrieves top-K chunks from Redis and synthesizes grounded answers via Gemini.
class RAGService:
    def __init__(
        self,
        vector_store: RedisVectorStore,
        embedding_service: EmbeddingService,
        ai_client: GoogleAIClient,
        top_k: int = DEFAULT_TOP_K,
    ):
        self.vector_store = vector_store
        self.embedding_service = embedding_service
        self.ai_client = ai_client
        self.top_k = top_k

    def query(self, question: str, top_k: int | None = None) -> dict[str, Any]:
        limit = top_k or self.top_k
        query_vec = self.embedding_service.embed_text(question)
        matches = self.vector_store.search(query_vec, limit=limit)

        if not matches:
            return {
                "answer": "Nenhum trecho relevante foi encontrado nos documentos indexados.",
                "sources": [],
            }

        context_blocks: list[str] = []
        sources: list[dict[str, Any]] = []

        for idx, item in enumerate(matches, start=1):
            source_name = item.get("source", "unknown")
            content = item.get("content", "")
            distance = item.get("distance", 0.0)
            context_blocks.append(f"[Fonte {idx} - {source_name}]\n{content}")
            sources.append(
                {
                    "document_id": item.get("document_id", ""),
                    "source": source_name,
                    "distance": round(float(distance), 4),
                    "snippet": content[:220],
                }
            )

        context_text = "\n\n".join(context_blocks)
        answer = self.ai_client.generate_rag_answer(
            question=question,
            context=context_text,
        )

        return {
            "answer": answer,
            "sources": sources,
        }