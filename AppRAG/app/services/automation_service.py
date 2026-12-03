import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.integrations.n8n_client import N8NClient

#Handles n8n workflow orchestration and fallback notifications.
class AutomationService:
    def __init__(self, n8n_client: N8NClient):
        self.n8n_client = n8n_client

    def notify_ingest_pipeline(self, document_id: str, file_name: str, mime_type: str, raw_content: str, chunk_count: int = 0, user_id: str | None = None) -> dict[str, Any]:
        payload = {
            "document_id": document_id,
            "file_name": file_name,
            "mime_type": mime_type,
            "raw_content": raw_content,
            "chunk_count": chunk_count,
            "user_id": user_id
        }
        return self.n8n_client.trigger_document_ingest(payload)

    def request_summary_automation(self, document_id: str, file_name: str, raw_content: str, user_id: str | None = None) -> dict[str, Any]:
        payload = {
            "document_id": document_id,
            "file_name": file_name,
            "raw_content": raw_content,
            "user_id": user_id
        }
        return self.n8n_client.trigger_document_summary(payload)