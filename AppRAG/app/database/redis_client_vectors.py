#TODO: Colocar o tratamento do .env para a pasta app/config

import os, redis, sys
from pathlib import Path
from typing import Any, cast

import numpy as np
from redis.commands.search.field import (TextField, TagField, VectorField)
from redis.commands.search.index_definition import (IndexDefinition, IndexType)
from redis.commands.search.query import Query

#Locates where the .env file must be and if its there.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import (
    REDIS_INDEX_NAME,
    REDIS_KEY_PREFIX,
    get_settings
)

#Finds the Redis inside config.env, connects with it, stores embeddings and runs KNN similarity search in Redis.
class RedisClient:
    def __init__(self, redis_url: str):
        uri = (redis_url or get_settings().redis_uri).strip()
        if not uri: 
            raise ValueError("The link for the Redis Uri was not found on config.env or in any valid variable on the enviroment...")
        
        self.client = redis.Redis.from_url(
            uri, 
            decode_responses = False, 
            socket_connect_timeout = 2, 
            socket_timeout = 5, 
            health_check_interval=30
        )

    def get_client(self) -> redis.Redis:
        return self.client

    def test_connection(self) -> bool:
        return bool(self.client.ping())

    def set_value(self, key: str, value: str) -> bool:
        return bool(self.client.set(key, value))

    def get_value(self, key: str)-> str:
        raw = self.client.get(key)
        if raw is None:
            print("O valor idiota retornou nulo, e agora?")
        return raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)

    def delete(self, *keys: str) -> int:
        if not keys:
            return 0
        return int(self.client.delete(*keys))


#Stores embeddings in Redis hashes and runs KNN similarity search filtered by user_id.
class RedisVectorStore:
    def __init__(self, redis_client: RedisClient, index_name: str = "documents_idx", prefix: str = "document:", vector_dimensions: int = 384, distance_metric: str = "COSINE"):
        self.redis_wrapper = redis_client
        self.redis: redis.Redis = redis_client.get_client()
        self.index_name = index_name
        self.prefix = prefix
        self.vector_dimensions = vector_dimensions
        self.distance_metric = distance_metric
        self.create_index()

    def create_index(self):
        schema = [
            TextField("content"),
            TagField("document_id"),
            TagField("source"),
            TagField("user_id"),
            VectorField(
                "embedding", "FLAT",
                {
                    "TYPE": "FLOAT32",
                    "DIM": self.vector_dimensions,
                    "DISTANCE_METRIC": self.distance_metric
                }
            )
        ]
        try:
            self.redis.ft(self.index_name).create_index(
                schema,
                definition=IndexDefinition(
                    prefix=[self.prefix],
                    index_type=IndexType.HASH
                )
            )
            print(f"Índice vetorial {self.index_name} criado!")
        except redis.ResponseError as error:
            if "Index already exists" in str(error):
                print("Index already exists")
            else:
                raise

    @staticmethod
    def _to_vector_bytes(embedding: list[float] | np.ndarray) -> bytes:
        arr = np.asarray(embedding, dtype=np.float32)
        return arr.tobytes()

    @staticmethod
    def _decode_field(value: Any)-> str:
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        return "" if value is None else str(value)

    @staticmethod
    def _escape_tag_value(value: str)-> str:
        escaped = value.replace("\\", "\\\\")
        for ch in r",.<>{}[]\"':;!@#$%^&*()-+=~|/":
            escaped = escaped.replace(ch, f"\\{ch}")
        return escaped

    def add_document(
        self,
        chunk_id: str,
        document_id: str,
        content: str,
        embedding: list[float] | np.ndarray,
        source: str,
        user_id: str,
    )-> str:
        if not user_id or not user_id.strip():
            raise ValueError("user_id is obrigatory and it cannot be NULL")

        clean_user_id = user_id.strip()
        vector_bytes = self._to_vector_bytes(embedding)
        key = f"{self.prefix}{chunk_id}"

        self.redis.hset(
            key,
            mapping={
                "content": content,
                "document_id": document_id,
                "source": source,
                "user_id": clean_user_id,
                "embedding": vector_bytes
            },
        )
        return key

    def search(self, query_embedding: list[float] | np.ndarray, limit: int = 5, user_id: str| None = None) -> list[dict[str, Any]]:
        vector_bytes = self._to_vector_bytes(query_embedding)

        if user_id and user_id.strip():
            escaped_user = self._escape_tag_value(user_id.strip())
            knn_expr = f"(@user_id:{{{escaped_user}}})=>[KNN {int(limit)} @embedding $vec AS distance]"
        else:
            knn_expr = f"*=>[KNN {int(limit)} @embedding $vec AS distance]"

        query = (
            Query(knn_expr)
            .sort_by("distance")
            .return_fields("content", "document_id", "source", "distance")
            .paging(0, limit)
            .dialect(2)
        )

        results = self.redis.ft(self.index_name).search(
            query,
            query_params={"vec": vector_bytes}
        )

        docs = cast(list[Any], getattr(results, "docs", []))
        documents: list[dict[str, Any]] = []
        for doc in docs:
            raw_dist = getattr(doc, "distance", 0.0)
            documents.append(
                {
                    "id": getattr(doc, "id", ""),
                    "content": self._decode_field(getattr(doc, "content", "")),
                    "document_id": self._decode_field(getattr(doc, "document_id", "")),
                    "source": self._decode_field(getattr(doc, "source", "")),
                    "user_id": self._decode_field(getattr(doc, "user_id", "")),
                    "distance": float(raw_dist),
                }
            )

        return documents

    def ping(self) -> bool:
        if hasattr(self.redis_wrapper, "test_connection"):
            return bool(self.redis_wrapper.test_connection())
        return bool(self.redis.ping())

if __name__ == "__main__":
    try:
        print("Connecting to Redis...")
        rc = RedisClient(f"{os.getenv('REDIS_URI')}")
        if not rc.test_connection():
            raise ConnectionError("PING didn't return True.")

        rc.set_value("set_test", "joined")
        assert rc.get_value("set_test") == "joined"
        rc.delete("set_test")
        print("Conexão com Redis validada com sucesso.")

        store = RedisVectorStore(rc, index_name=REDIS_INDEX_NAME, prefix=REDIS_KEY_PREFIX, vector_dimensions=384)
        fake_embedding = np.random.rand(384).astype(np.float32)
        test_user = "Ygona_Moura_2382348afucodi"
        store.add_document(
            chunk_id="chunk_001",
            document_id="doc_teste",
            content="Trecho de exemplo sobre RAG e busca vetorial.",
            embedding=fake_embedding,
            source="exemplo.txt",
            user_id=test_user,
        )
        hits = store.search(fake_embedding, limit=1)
        print("Test search:", hits)

    except redis.RedisError as e:
        print(f"Redis Error: {e}")
        raise
    except Exception as e:
        print(f"Crítical Error on initialization/test: {e}")
        raise
