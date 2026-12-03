import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PyQt6.QtCore import QThread, pyqtSignal
from app.services.chat_service import ChatService

#Runs RAG question-answering and history persistence asynchronously.
class ChatWorker(QThread):
    response_ready = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        chat_service: ChatService,
        question: str,
        parent=None,
    ):
        super().__init__(parent)
        self.chat_service = chat_service
        self.question = question

    def run(self) -> None:
        try:
            result = self.chat_service.ask(self.question)
            self.response_ready.emit(result)
        except Exception as exc:
            self.error_occurred.emit(str(exc))