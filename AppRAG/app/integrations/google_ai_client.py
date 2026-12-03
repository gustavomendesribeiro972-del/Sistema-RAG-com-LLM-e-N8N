import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from google import genai
from google.genai import types
from app.config import get_settings

#Wrapper around Google GenAI SDK for embeddings and grounded RAG answers.
class GoogleAIClient:
    def __init__(self, api_key: str | None = None, chat_model: str | None = None, embedding_model: str | None = None):
        cfg = get_settings()
        key = (api_key or cfg.google_api_key).strip()
        if not key:
            raise ValueError("GOOGLE_API_KEY must be set in config.env.")

        self.client = genai.Client(api_key=key)
        self.chat_model = chat_model or cfg.chat_model
        self.embedding_model = embedding_model or cfg.embedding_model

    def generate_embedding(self, text: str, output_dimensionality: int | None = None,) -> list[float]:
        config = None
        if output_dimensionality:
            config = types.EmbedContentConfig(output_dimensionality=output_dimensionality)

        response = self.client.models.embed_content(model=self.embedding_model, contents=text, config=config)
        embeddings = getattr(response, "embeddings", None) or []
        if not embeddings:
            raise RuntimeError(f"Google AI returned empty embeddings or model '{self.embedding_model}'.")
        
        first = embeddings[0]
        values = getattr(first, "values", None)
        if values is None and isinstance(first, dict):
            values = first.get("values")

        if not values:
            raise RuntimeError(
                f"Embedding item had no 'values' attribute/key: {type(first).__name__}"
            )

        return list(values)

    def generate_rag_answer(self, question: str, context: str) -> str:
        prompt = (
            "You are an AI academic document assistant.\n"
            "Answer the user question strictly using the retrieved context below.\n"
            "If the context does not contain enough information, state that clearly.\n"
            "Cite the source names when relevant.\n\n"
            f"### Retrieved Context:\n{context}\n\n"
            f"### Question:\n{question}"
        )
        response = self.client.models.generate_content( model=self.chat_model, contents=prompt)
        return (response.text or "").strip()

    def summarize_text(self, text: str) -> str:
        prompt = (
            "Summarize the following document clearly in bullet points, "
            "highlighting key concepts and conclusions:\n\n"
            f"{text[:15000]}"
        )
        response = self.client.models.generate_content(model=self.chat_model, contents=prompt)
        return (response.text or "").strip()