import os
import sys
from dataclasses import dataclass

from dotenv import load_dotenv

from app.config.constants import CONFIG_ENV_PATH

if not CONFIG_ENV_PATH.exists():
    print(f"Error: Configuration file not found at '{CONFIG_ENV_PATH}'.", file=sys.stderr)
    sys.exit(1)

load_dotenv(CONFIG_ENV_PATH)


@dataclass(frozen=True)
class Settings:
    redis_uri: str
    vector_dimensions: int = 384

    supabase_url: str = ""
    supabase_key: str = ""

    mongodb_uri: str = ""
    mongodb_db_name: str = ""

    google_api_key: str = ""
    embedding_model: str = ""
    chat_model: str = ""

    n8n_ingest_webhook_url: str | None = None
    n8n_summary_webhook_url: str | None = None


def _require_env(var_name: str) -> str:
    value = os.getenv(var_name, "").strip()
    if not value:
        raise ValueError(f"Missing required environment variable '{var_name}' in config.env.")
    return value


def get_settings() -> Settings:
    supabase_key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.getenv("SUPABASE_KEY", "").strip()
    )
    if not supabase_key:
        raise ValueError(
            "Missing 'SUPABASE_SERVICE_ROLE_KEY' or 'SUPABASE_KEY' in config.env."
        )

    return Settings(
        redis_uri=_require_env("REDIS_URI"),
        vector_dimensions=int(os.getenv("VECTOR_DIMENSIONS", "384")),
        supabase_url=_require_env("SUPABASE_URL"),
        supabase_key=supabase_key,
        mongodb_uri=os.getenv("MONGODB_URI", "").strip(),
        mongodb_db_name=os.getenv("MONGODB_DB_NAME", "documind_ai").strip(),
        google_api_key=_require_env("GOOGLE_API_KEY"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "models/text-embedding-004").strip(),
        chat_model=os.getenv("CHAT_MODEL", "gemini-2.5-flash").strip(),
        n8n_ingest_webhook_url=os.getenv("N8N_INGEST_WEBHOOK_URL", "").strip() or None,
        n8n_summary_webhook_url=os.getenv("N8N_SUMMARY_WEBHOOK_URL", "").strip() or None,
    )