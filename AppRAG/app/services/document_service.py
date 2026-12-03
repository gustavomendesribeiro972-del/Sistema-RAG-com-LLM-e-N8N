import mimetypes
import sys
import uuid
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.document_loader import DocumentLoader
from app.database.supabase_client import SupabaseClient
from app.integrations.mini_rag_adapter import MiniRAGAdapter
from app.services.automation_service import AutomationService

#Coordinates document ingestion across n8n, Supabase RPCs, MiniRAG, Redis, and MongoDB.
class DocumentService:
    def __init__(self, supabase_client: SupabaseClient, mini_rag_adapter: MiniRAGAdapter, automation_service: AutomationService | None = None):
        self.supabase = supabase_client
        self.mini_rag = mini_rag_adapter
        self.automation = automation_service

    def ingest_document(self, file_path: str | Path, use_n8n: bool = True, user_id: str | None = None) -> dict[str, Any]:
        active_user_id = user_id or getattr(self.supabase, "user_id", None)
        path = Path(file_path)
        document_id = f"doc_{uuid.uuid4().hex[:12]}"
        mime_type = mimetypes.guess_type(path.name)[0] or "text/plain"
        raw_text = DocumentLoader.load_text(path)

        # 1. Store original document in Supabase via RPC
        store_params: dict[str, Any] = {
            "p_document_id": document_id,
            "p_file_name": path.name,
            "p_mime_type": mime_type,
            "p_raw_content": raw_text,
        }
        if active_user_id:
            store_params["p_user_id"] = active_user_id

        self.supabase.call_rpc("fn_store_raw_document", store_params)

        try:
            index_result = self.mini_rag.index_raw_text(
                document_id=document_id,
                source_name=path.name,
                raw_text=raw_text,
                user_id=active_user_id,
                extra_metadata={"file_path": str(path), "mime_type": mime_type},
            )
            chunk_count = int(index_result["chunk_count"])

            finalize_params: dict[str, Any] = {
                "p_document_id": document_id,
                "p_status": "completed",
                "p_chunk_count": chunk_count,
                "p_error_message": None,
            }
            if active_user_id:
                finalize_params["p_user_id"] = active_user_id

            self.supabase.call_rpc("fn_finalize_document_ingestion", finalize_params)

            n8n_response: dict[str, Any] = {"status": "skipped"}
            if use_n8n and self.automation and self.automation.n8n_client.ingest_webhook_url:
                n8n_response = self.automation.notify_ingest_pipeline(
                    document_id=document_id,
                    file_name=path.name,
                    mime_type=mime_type,
                    raw_content=raw_text,
                    chunk_count=chunk_count,
                    user_id=active_user_id,
                )

            return {
                "document_id": document_id,
                "source_name": path.name,
                "chunk_count": chunk_count,
                "status": "completed",
                "user_id": active_user_id,
                "n8n": n8n_response,
            }

        except Exception as exc:
            error_params: dict[str, Any] = {
                "p_document_id": document_id,
                "p_status": "failed",
                "p_chunk_count": 0,
                "p_error_message": str(exc),
            }
            if active_user_id:
                error_params["p_user_id"] = active_user_id

            self.supabase.call_rpc("fn_finalize_document_ingestion", error_params)
            raise

    def list_documents(self, user_id: str | None) -> list[dict[str, Any]]:
        raw_user_id = user_id or getattr(self.supabase, "user_id", None)
        active_user_id: str | None = str(raw_user_id) if raw_user_id is not None else None
        if active_user_id and hasattr(self.supabase, "list_documents_by_user"):
            return self.supabase.list_documents()
        return self.supabase.list_documents()