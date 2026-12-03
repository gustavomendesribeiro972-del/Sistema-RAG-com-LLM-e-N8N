import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import requests

from app.config import get_settings

#HTTP client for triggering n8n webhooks (document ingest & summary).
class N8NClient:
    def __init__(self, ingest_webhook_url: str | None = None, summary_webhook_url: str | None = None, timeout: int = 30,):
        cfg = get_settings()
        self.ingest_webhook_url = ingest_webhook_url or cfg.n8n_ingest_webhook_url
        self.summary_webhook_url = summary_webhook_url or cfg.n8n_summary_webhook_url
        self.timeout = timeout

    def trigger_document_ingest(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.ingest_webhook_url:
            raise ValueError("N8N_INGEST_WEBHOOK_URL is not configured in config.env.")

        response = requests.post(
            self.ingest_webhook_url,
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json() if response.content else {"status": "accepted"}

    def trigger_document_summary(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.summary_webhook_url:
            raise ValueError("N8N_SUMMARY_WEBHOOK_URL is not configured in config.env.")

        response = requests.post(
            self.summary_webhook_url,
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json() if response.content else {"status": "accepted"}