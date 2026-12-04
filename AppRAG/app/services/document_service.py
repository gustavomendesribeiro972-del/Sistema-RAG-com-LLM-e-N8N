import uuid
from pathlib import Path
from typing import Any


class DocumentService:
    def __init__(
        self,
        supabase_client: Any,
        mini_rag_adapter: Any,
        automation_service: Any | None = None,
    ) -> None:
        self.supabase_client = supabase_client
        self.mini_rag_adapter = mini_rag_adapter
        self.automation_service = automation_service

    def ingest_document(
        self,
        file_path: str,
        user_id: str,
        use_n8n: bool = False,
        source_name: str | None = None,
    ) -> dict[str, Any]:
        resolved_user_id = str(user_id).strip() if user_id is not None else ""
        if not resolved_user_id:
            raise ValueError("user_id é obrigatório para indexar o documento.")

        path_obj = Path(file_path)
        if not path_obj.exists() or not path_obj.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

        resolved_source_name = (
            str(source_name).strip() if source_name and str(source_name).strip() else path_obj.name
        )
        doc_id = str(uuid.uuid4())

        doc_record: dict[str, Any] = {
            "document_id": doc_id,
            "user_id": resolved_user_id,
            "file_name": path_obj.name,
            "source_name": resolved_source_name,
            "status": "processing",
            "error_message": None,
        }

        self._create_document_record(doc_record)

        try:
            if (
                use_n8n
                and self.automation_service is not None
                and hasattr(self.automation_service, "trigger_ingestion")
            ):
                self.automation_service.trigger_ingestion(
                    file_path=str(path_obj),
                    user_id=resolved_user_id,
                    document_id=doc_id,
                    source_name=resolved_source_name,
                )

            if hasattr(self.mini_rag_adapter, "index_file"):
                rag_result = self.mini_rag_adapter.index_file(
                    document_id=doc_id,
                    file_path=path_obj,
                    user_id=resolved_user_id,
                    source_name=resolved_source_name,
                )
            else:
                from app.core.document_loader import DocumentLoader

                raw_text = DocumentLoader.load_text(path_obj)
                rag_result = self.mini_rag_adapter.index_raw_text(
                    doc_id,
                    resolved_source_name,
                    raw_text,
                    resolved_user_id,
                    extra_metadata={"file_path": str(path_obj)},
                )

            self._update_document_status(
                doc_id=doc_id,
                user_id=resolved_user_id,
                status="indexed",
                error_message=None,
            )

            output: dict[str, Any] = {
                "document_id": doc_id,
                "user_id": resolved_user_id,
                "file_name": path_obj.name,
                "source_name": resolved_source_name,
                "status": "indexed",
            }
            if isinstance(rag_result, dict) and "chunk_count" in rag_result:
                output["chunk_count"] = rag_result["chunk_count"]
            return output

        except Exception as exc:
            self._update_document_status(
                doc_id=doc_id,
                user_id=resolved_user_id,
                status="error",
                error_message=f"{type(exc).__name__}: {exc}",
            )
            raise

    def _create_document_record(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        supa = self.supabase_client
        for method_name in ("create_document", "insert_document"):
            fn = getattr(supa, method_name, None)
            if callable(fn):
                res = fn(payload)
                return res if isinstance(res, dict) else None

        if hasattr(supa, "client") and supa.client is not None:
            data = supa.client.table("documents").insert(payload).execute().data
            if isinstance(data, list) and data and isinstance(data[0], dict):
                return data[0]
        return None

    def _update_document_status(
        self,
        doc_id: str,
        user_id: str,
        status: str,
        error_message: str | None = None,
    ) -> None:
        if not doc_id:
            return
        supa = self.supabase_client
        patch: dict[str, Any] = {"status": status, "error_message": error_message}

        for method_name in ("update_document", "update_document_status"):
            fn = getattr(supa, method_name, None)
            if callable(fn):
                try:
                    fn(doc_id, patch, user_id=user_id)
                except TypeError:
                    fn(doc_id, patch)
                return

        if hasattr(supa, "client") and supa.client is not None:
            (
                supa.client.table("documents")
                .update(patch)
                .eq("document_id", doc_id)
                .eq("user_id", user_id)
                .execute()
            )

    def list_documents(self, user_id: str) -> list[dict[str, Any]]:
        resolved_user_id = str(user_id).strip() if user_id is not None else ""
        if not resolved_user_id:
            return []

        supa = self.supabase_client
        for method_name in ("list_documents", "get_documents_by_user"):
            fn = getattr(supa, method_name, None)
            if callable(fn):
                data = fn(resolved_user_id)
                if isinstance(data, list):
                    return [item for item in data if isinstance(item, dict)]
                return []

        if hasattr(supa, "client") and supa.client is not None:
            data = (
                supa.client.table("documents")
                .select("*")
                .eq("user_id", resolved_user_id)
                .execute()
                .data
            )
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
        return []

    def delete_document(self, doc_id: str, user_id: str | None = None) -> None:
        resolved_doc_id = str(doc_id).strip() if doc_id is not None else ""
        if not resolved_doc_id:
            raise ValueError("doc_id é obrigatório para remover o documento.")

        supa = self.supabase_client
        for method_name in ("delete_document", "remove_document"):
            fn = getattr(supa, method_name, None)
            if callable(fn):
                try:
                    fn(resolved_doc_id, user_id=user_id)
                except TypeError:
                    fn(resolved_doc_id)
                return

        if hasattr(supa, "client") and supa.client is not None:
            query = supa.client.table("documents").delete().eq("document_id", resolved_doc_id)
            if user_id:
                query = query.eq("user_id", str(user_id).strip())
            query.execute()