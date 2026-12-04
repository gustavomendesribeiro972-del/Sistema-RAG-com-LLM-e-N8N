from typing import Any, Callable, TYPE_CHECKING
from PyQt6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.workers.base_worker import BaseTaskWorker, run_in_worker

if TYPE_CHECKING:
    from main import AppContainer


class ChatScreen(QWidget):
    def __init__(
        self,
        container: "AppContainer",
        workers_list: list[BaseTaskWorker],
        on_log: Callable[[str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.container = container
        self._workers = workers_list
        self._log = on_log
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        group = QGroupBox("Chat RAG e Histórico")
        box_layout = QVBoxLayout(group)

        ask_row = QHBoxLayout()
        self.txt_question = QLineEdit()
        self.txt_question.setPlaceholderText("Digite uma pergunta para testar o RAG...")
        self.btn_ask = QPushButton("Perguntar ao RAG")
        self.btn_ask.clicked.connect(self._on_ask)
        self.btn_history = QPushButton("Ver Histórico (5)")
        self.btn_history.clicked.connect(self._on_history)

        ask_row.addWidget(self.txt_question)
        ask_row.addWidget(self.btn_ask)
        ask_row.addWidget(self.btn_history)

        self.txt_answer = QPlainTextEdit()
        self.txt_answer.setReadOnly(True)
        self.txt_answer.setPlaceholderText("As respostas do RAG e do histórico aparecerão aqui...")

        box_layout.addLayout(ask_row)
        box_layout.addWidget(self.txt_answer)
        layout.addWidget(group)

    def _on_ask(self) -> None:
        question = self.txt_question.text().strip()
        if not question:
            QMessageBox.warning(self, "Pergunta vazia", "Digite uma pergunta para o RAG.")
            return

        chat_service = self.container.chat_service
        self._log(f"[RAG] Pergunta: {question}")

        def _run() -> dict[str, Any]:
            return chat_service.ask(question)

        def _ok(res: dict[str, Any]) -> None:
            answer = res.get("answer", res) if isinstance(res, dict) else res
            sources = res.get("sources", []) if isinstance(res, dict) else []
            self.txt_answer.setPlainText(f"Resposta:\n{answer}\n\nFontes: {len(sources)}")
            self._log(f"[RAG RESPOSTA] {answer}")
            self._log(f"[RAG FONTES] {len(sources)} fonte(s)")

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log)

    def _on_history(self) -> None:
        history_service = self.container.history_service
        self._log("[HISTÓRICO] Buscando últimos 5 itens...")

        def _run() -> list[Any]:
            return history_service.get_history(limit=5)

        def _ok(items: list[Any]) -> None:
            formatted = "\n".join(f"- {item}" for item in items) if items else "(Sem itens no histórico)"
            self.txt_answer.setPlainText(f"Histórico ({len(items)} item(ns)):\n{formatted}")
            self._log(f"[HISTÓRICO] {len(items)} item(ns): {items[:2]}")

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log)