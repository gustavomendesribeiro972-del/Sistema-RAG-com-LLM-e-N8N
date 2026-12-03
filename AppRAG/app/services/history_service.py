import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database.supabase_client import SupabaseClient

#Manages reading and writing RAG chat history in Supabase.
class HistoryService:
    def __init__(self, supabase_client: SupabaseClient):
        self.supabase = supabase_client

    def record_interaction(self, question: str, answer: str, sources: list[dict[str, Any]]) -> None:
        self.supabase.save_chat_history(question=question,answer=answer,sources=sources,)

    def get_history(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.supabase.list_chat_history(limit=limit)