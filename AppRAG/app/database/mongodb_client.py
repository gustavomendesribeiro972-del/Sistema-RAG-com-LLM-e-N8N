import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.config import get_settings

#Manages MongoDB connection and document/chunk metadata persistence.
class MongoDBClient:
    def __init__(self, uri: str | None = None, db_name: str | None = None):
        cfg = get_settings()
        mongo_uri = (uri or cfg.mongodb_uri).strip()
        database_name = (db_name or cfg.mongodb_db_name).strip()

        if not mongo_uri:
            raise ValueError("MONGODB_URI must be configured in config.env.")

        self.client: MongoClient[dict[str, Any]] = MongoClient(
            mongo_uri,
            serverSelectionTimeoutMS=5000,
        )
        self.db: Database[dict[str, Any]] = self.client[database_name]
        self.chunks_collection: Collection[dict[str, Any]] = self.db["document_chunks"]
        self.docs_collection: Collection[dict[str, Any]] = self.db["documents_metadata"]

    def test_connection(self) -> bool:
        result = self.client.admin.command("ping")
        return bool(result.get("ok") == 1)

    def save_document_metadata(
        self,
        document_id: str,
        source: str,
        chunk_count: int,
        user_id: str | None,
        extra: dict[str, Any] | None = None
    ) -> None:
        payload: dict[str, Any] = {
            "document_id": document_id,
            "source": source,
            "chunk_count": chunk_count,
            "user_id": user_id,
            "updated_at": datetime.now(timezone.utc),
        }
        if extra:
            payload.update(extra)

        self.docs_collection.update_one(
            {"document_id": document_id},
            {"$set": payload, "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
            upsert=True,
        )

    def save_chunk_metadata(
        self,
        chunk_id: str,
        document_id: str,
        source: str,
        content: str,
        redis_key: str,
        user_id: str | None
    ) -> None:
        self.chunks_collection.update_one(
            {"chunk_id": chunk_id},
            {
                "$set": {
                    "document_id": document_id,
                    "source": source,
                    "content": content,
                    "redis_key": redis_key,
                    "user_id": user_id,
                    "updated_at": datetime.now(timezone.utc),
                },
                "$setOnInsert": {"created_at": datetime.now(timezone.utc)},
            },
            upsert=True,
        )

    def close(self) -> None:
        self.client.close()


if __name__ == "__main__":
    settings = get_settings()
    mongo = MongoDBClient(settings.mongodb_uri, settings.mongodb_db_name)
    print("MongoDB ping:", mongo.test_connection())
    mongo.close()