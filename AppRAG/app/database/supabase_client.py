import sys
from pathlib import Path
from typing import Any, cast

#Locates where the .env file must be and if its there.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from supabase import Client, create_client
from app.config import get_settings

#Manages Supabase connection and RPC/table operations when RLS is enabled.
class SupabaseClient:
    def __init__(self, url: str | None = None, key: str | None = None):
        cof = get_settings()
        supabase_url = (url or cof.supabase_url).strip()
        supabase_key = (key or cof.supabase_key).strip()

        if not supabase_url or not supabase_key: raise ValueError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_KEY) must be set in config.env.")

        self.client: Client = create_client(supabase_url, supabase_key)

    def set_session(self, user_id: str | None, access_token: str| None = None) -> None:
        self.user_id = user_id
        if access_token:
            self.client.postgrest.auth(access_token)

    def call_rpc(self, function_name: str, params: dict[str, Any] | None = None) -> Any:
        response = self.client.rpc(function_name, params or {}).execute()
        return response.data

    def list_documents(self) -> list[dict[str, Any]]:
        query = self.client.table("documents").select("*")
        if self.user_id:
            query = query.eq("user_id", self.user_id)
        response = query.order("created_at", desc=True).execute()
        return cast(list[dict[str, Any]], response.data or [])

    def save_chat_history(self, question: str, answer: str, sources: list[dict[str, Any]]) -> None:
        payload: dict[str, Any] = {
            "question": question,
            "answer": answer,
            "sources": sources,
        }
        if self.user_id:
            payload["user_id"] = self.user_id
        self.client.table("chat_history").insert(payload).execute()

    def list_chat_history(self, limit: int = 50) -> list[dict[str, Any]]:
        query = self.client.table("chat_history").select("*")
        if self.user_id:
            query = query.eq("user_id", self.user_id)
        response = query.order("created_at", desc=True).limit(limit).execute()
        return cast(list[dict[str, Any]], response.data or [])