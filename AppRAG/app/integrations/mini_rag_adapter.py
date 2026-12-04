import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.document_loader import DocumentLoader
from app.core.embedding_service import EmbeddingService
from app.core.text_splitter import TextSplitter
from app.database.mongodb_client import MongoDBClient
from app.database.redis_client_vectors import RedisVectorStore

#Executes extraction, chunking, embedding generation, and Redis + MongoDB storage.
class MiniRAGAdapter:
    def __init__(
        self,
        vector_store: RedisVectorStore,
        mongo_client: MongoDBClient,
        embedding_service: EmbeddingService,
        splitter: TextSplitter | None = None,
    ) -> None:
        self.vector_store = vector_store
        self.mongo_client = mongo_client
        self.embedding_service = embedding_service
        self.splitter = splitter or TextSplitter()

    def index_file(
        self,
        document_id: str,
        file_path: str | Path,
        user_id: str,
        source_name: str | None = None,
    ) -> dict[str, Any]:
        path = Path(file_path)
        raw_text = DocumentLoader.load_text(path)
        resolved_source = (
            str(source_name).strip() if source_name and str(source_name).strip() else path.name
        )
        return self.index_raw_text(
            document_id=document_id,
            source_name=resolved_source,
            raw_text=raw_text,
            user_id=user_id,
            extra_metadata={"file_path": str(path)},
        )

    def index_raw_text(
        self,
        document_id: str,
        source_name: str,
        raw_text: str,
        user_id: str,
        extra_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        chunks = self.splitter.split_text(raw_text)
        if not chunks:
            raise ValueError(f"No extractable text found for '{source_name}'.")

        embeddings = self.embedding_service.embed_batch(chunks)

        for idx, (chunk_text, vector) in enumerate(zip(chunks, embeddings)):
            chunk_id = f"{document_id}_chunk_{idx:04d}"
            redis_key = self.vector_store.add_document(
                chunk_id=chunk_id,
                document_id=document_id,
                content=chunk_text,
                embedding=vector,
                source=source_name,
                user_id=user_id,
            )
            self.mongo_client.save_chunk_metadata(
                chunk_id=chunk_id,
                document_id=document_id,
                source=source_name,
                content=chunk_text,
                redis_key=redis_key,
                user_id=user_id,
            )

        self.mongo_client.save_document_metadata(
            document_id=document_id,
            source=source_name,
            chunk_count=len(chunks),
            user_id=user_id,
            extra=extra_metadata,
        )

        return {
            "document_id": document_id,
            "source_name": source_name,
            "chunk_count": len(chunks),
            "raw_text": raw_text,
            "user_id": user_id,
        }