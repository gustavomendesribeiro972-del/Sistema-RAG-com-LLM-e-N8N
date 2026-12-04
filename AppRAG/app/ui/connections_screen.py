from typing import Any, Callable, TYPE_CHECKING
from PyQt6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.workers.base_worker import BaseTaskWorker, run_in_worker

if TYPE_CHECKING:
    from main import AppContainer


class ConnectionsScreen(QWidget):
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
        self._refresh_config_label()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        conn_group = QGroupBox("Configurações e Conexões (MongoDB, Redis, Google AI)")
        conn_layout = QVBoxLayout(conn_group)

        self.lbl_config = QLabel("Carregando configurações...")
        self.lbl_config.setWordWrap(True)

        self.btn_test = QPushButton("Testar Conexões e Embedding")
        self.btn_test.clicked.connect(self._on_test)

        conn_layout.addWidget(self.lbl_config)
        conn_layout.addWidget(self.btn_test)
        layout.addWidget(conn_group)

        log_group = QGroupBox("Log Geral da Aplicação")
        log_layout = QVBoxLayout(log_group)

        self.txt_log = QPlainTextEdit()
        self.txt_log.setReadOnly(True)

        btn_row = QHBoxLayout()
        self.btn_clear = QPushButton("Limpar Log")
        self.btn_clear.clicked.connect(self.txt_log.clear)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_clear)

        log_layout.addWidget(self.txt_log)
        log_layout.addLayout(btn_row)
        layout.addWidget(log_group)

    def _refresh_config_label(self) -> None:
        cfg = self.container.settings
        self.lbl_config.setText(
            f"Supabase: {cfg.supabase_url} | MongoDB: {cfg.mongodb_db_name} | "
            f"Chat: {cfg.chat_model} | Embed: {cfg.embedding_model} ({cfg.vector_dimensions}d)"
        )

    def append_log(self, msg: str) -> None:
        self.txt_log.appendPlainText(msg)

    def _on_test(self) -> None:
        c = self.container
        self.append_log("[TESTE] Verificando MongoDB, Redis, VectorStore e EmbeddingService...")

        def _run() -> dict[str, Any]:
            mongo_ok = c.mongo.test_connection()
            redis_ok = c.redis_client.test_connection()
            store_ok = c.vector_store.ping()
            vec = c.embedding_service.embed_text("teste de conexao")
            return {
                "mongo_ping": mongo_ok,
                "redis_ping": redis_ok,
                "store_ping": store_ok,
                "embedding_dim": len(vec),
            }

        def _ok(res: dict[str, Any]) -> None:
            self.append_log(f"[CONEXÕES] {res}")

        run_in_worker(self, self._workers, _run, _ok, on_log=self.append_log)