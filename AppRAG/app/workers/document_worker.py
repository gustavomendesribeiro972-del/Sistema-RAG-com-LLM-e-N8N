import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PyQt6.QtCore import QThread, pyqtSignal
from app.services.document_service import DocumentService

#Runs document ingestion asynchronously off the PyQt6 UI thread.
class DocumentWorker(QThread):
    finished_ingestion = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        document_service: DocumentService,
        file_path: str | Path,
        user_id: str,
        use_n8n: bool = True,
        parent=None,
    ):
        super().__init__(parent)
        self.document_service = document_service
        self.file_path = Path(file_path)
        self.use_n8n = use_n8n
        self.user_id = user_id

    def run(self) -> None:
        try:
            result = self.document_service.ingest_document(
                file_path=str(self.file_path),
                use_n8n=self.use_n8n,
                user_id=self.user_id,
            )
            self.finished_ingestion.emit(result)
        except Exception as exc:
            self.error_occurred.emit(str(exc))