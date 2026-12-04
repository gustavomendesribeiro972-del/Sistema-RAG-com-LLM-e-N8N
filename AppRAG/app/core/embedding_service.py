import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
from app.config import get_settings
from app.integrations.google_ai_client import GoogleAIClient

#Generates normalized float32 embeddings matching Redis vector dimensions.
class EmbeddingService:
    def __init__(
        self,
        ai_client: GoogleAIClient | None = None,
        expected_dim: int | None = None,
    ):
        cfg = get_settings()
        self.ai_client = ai_client or GoogleAIClient()
        self.expected_dim = expected_dim if expected_dim is not None else cfg.vector_dimensions

    def embed_text(self, text: str) -> np.ndarray:
        raw_vector = self.ai_client.generate_embedding(
            text=text,
            output_dimensionality=self.expected_dim,
        )
        vec = np.asarray(raw_vector, dtype=np.float32)

        if vec.shape[0] != self.expected_dim:
            raise ValueError(
                f"Embedding dimension mismatch: got {vec.shape[0]}, expected {self.expected_dim}."
            )

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return vec

    def embed_batch(self, texts: list[str]) -> list[np.ndarray]:
        return [self.embed_text(item) for item in texts]