from dataclasses import dataclass
import sys
from pathlib import Path
from typing import Any, Callable

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import Settings, get_settings
from app.core.embedding_service import EmbeddingService
from app.core.rag_service import RAGService
from app.database.mongodb_client import MongoDBClient
from app.database.redis_client_vectors import RedisClient, RedisVectorStore
from app.database.supabase_client import SupabaseClient
from app.integrations.google_ai_client import GoogleAIClient
from app.integrations.mini_rag_adapter import MiniRAGAdapter
from app.integrations.n8n_client import N8NClient
from app.services.auth_service import AuthService
from app.services.automation_service import AutomationService
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService
from app.services.history_service import HistoryService


@dataclass
class AppContainer:
    settings: Settings
    mongo: MongoDBClient
    redis_client: RedisClient
    vector_store: RedisVectorStore
    ai_client: GoogleAIClient
    embedding_service: EmbeddingService
    auth_service: AuthService
    supabase_client: SupabaseClient
    automation_service: AutomationService
    mini_rag_adapter: MiniRAGAdapter
    document_service: DocumentService
    rag_service: RAGService
    history_service: HistoryService
    chat_service: ChatService

    def close(self) -> None:
        try:
            self.mongo.close()
        except Exception:
            pass


def build_services(settings: Settings | None = None) -> AppContainer:
    cfg = settings or get_settings()

    mongo = MongoDBClient(cfg.mongodb_uri, cfg.mongodb_db_name)
    redis_client = RedisClient(cfg.redis_uri)
    vector_store = RedisVectorStore(
        redis_client=redis_client,
        vector_dimensions=cfg.vector_dimensions,
    )

    ai_client = GoogleAIClient()
    embedding_service = EmbeddingService(
        ai_client=ai_client,
        expected_dim=cfg.vector_dimensions,
    )

    auth_service = AuthService()
    supabase_client = SupabaseClient()

    n8n_client = N8NClient()
    automation_service = AutomationService(n8n_client)

    mini_rag_adapter = MiniRAGAdapter(
        vector_store=vector_store,
        mongo_client=mongo,
        embedding_service=embedding_service,
    )
    document_service = DocumentService(
        supabase_client=supabase_client,
        mini_rag_adapter=mini_rag_adapter,
        automation_service=automation_service,
    )
    rag_service = RAGService(
        vector_store=vector_store,
        embedding_service=embedding_service,
        ai_client=ai_client,
    )
    history_service = HistoryService(supabase_client=supabase_client)
    chat_service = ChatService(
        rag_service=rag_service,
        history_service=history_service,
    )

    return AppContainer(
        settings=cfg,
        mongo=mongo,
        redis_client=redis_client,
        vector_store=vector_store,
        ai_client=ai_client,
        embedding_service=embedding_service,
        auth_service=auth_service,
        supabase_client=supabase_client,
        automation_service=automation_service,
        mini_rag_adapter=mini_rag_adapter,
        document_service=document_service,
        rag_service=rag_service,
        history_service=history_service,
        chat_service=chat_service,
    )


class TaskWorker(QThread):
    finished_ok = pyqtSignal(object)
    finished_err = pyqtSignal(str)

    def __init__(self, fn: Callable[[], Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            result = self._fn()
            self.finished_ok.emit(result)
        except Exception as exc:
            self.finished_err.emit(f"{type(exc).__name__}: {exc}")


class DebugTestWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("AppRAG — Painel de Testes (PyQt6)")
        self.resize(860, 760)

        self.container: AppContainer | None = None
        self._workers: list[TaskWorker] = []

        self._build_ui()
        self._init_container()

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)

        root = QWidget()
        scroll.setWidget(root)
        layout = QVBoxLayout(root)
        layout.setSpacing(10)

        # 1. Config & Conexões
        conn_group = QGroupBox("1. Configurações e Conexões (MongoDB, Redis, Google AI)")
        conn_layout = QVBoxLayout(conn_group)
        self.lbl_config_info = QLabel("Carregando configurações...")
        self.lbl_config_info.setWordWrap(True)
        self.btn_test_conn = QPushButton("Testar Conexões e Embedding")
        self.btn_test_conn.clicked.connect(self._on_test_connections)
        conn_layout.addWidget(self.lbl_config_info)
        conn_layout.addWidget(self.btn_test_conn)
        layout.addWidget(conn_group)

        # 2. Autenticação Supabase
        auth_group = QGroupBox("2. Autenticação (Supabase Auth)")
        auth_form = QFormLayout(auth_group)
        self.combo_auth_mode = QComboBox()
        self.combo_auth_mode.addItems(["Login (sign_in)", "Cadastro (sign_up)"])
        self.combo_auth_mode.currentIndexChanged.connect(self._on_auth_mode_changed)

        self.txt_email = QLineEdit()
        self.txt_email.setPlaceholderText("ex.: teste01@meusistema.com")

        self.txt_password = QLineEdit()
        self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_password.setPlaceholderText("Senha")

        self.txt_display_name = QLineEdit()
        self.txt_display_name.setPlaceholderText("Opcional no cadastro")

        self.btn_auth = QPushButton("Executar Auth")
        self.btn_auth.clicked.connect(self._on_auth_submit)

        self.lbl_active_user = QLabel("user_id ativo: nenhum")

        auth_form.addRow("Modo:", self.combo_auth_mode)
        auth_form.addRow("Email:", self.txt_email)
        auth_form.addRow("Senha:", self.txt_password)
        auth_form.addRow("Display name:", self.txt_display_name)
        auth_form.addRow(self.btn_auth)
        auth_form.addRow(self.lbl_active_user)
        layout.addWidget(auth_group)
        self._on_auth_mode_changed(0)

        # 3. Ingestão de Arquivo
        ingest_group = QGroupBox("3. Ingestão de Documento (.txt / .md / .pdf)")
        ingest_form = QFormLayout(ingest_group)

        file_row = QHBoxLayout()
        self.txt_file_path = QLineEdit()
        self.txt_file_path.setPlaceholderText("Selecione ou informe o caminho do arquivo")
        self.btn_browse = QPushButton("Procurar...")
        self.btn_browse.clicked.connect(self._on_browse_file)
        file_row.addWidget(self.txt_file_path)
        file_row.addWidget(self.btn_browse)

        self.txt_ingest_user_id = QLineEdit()
        self.txt_ingest_user_id.setPlaceholderText("Obrigatório (preenchido ao autenticar)")

        self.chk_use_n8n = QCheckBox("Acionar n8n na ingestão")

        self.btn_ingest = QPushButton("Ingerir Documento")
        self.btn_ingest.clicked.connect(self._on_ingest_document)

        ingest_form.addRow("Arquivo:", file_row)
        ingest_form.addRow("user_id:", self.txt_ingest_user_id)
        ingest_form.addRow("", self.chk_use_n8n)
        ingest_form.addRow(self.btn_ingest)
        layout.addWidget(ingest_group)

        # 4. Chat RAG e Histórico
        chat_group = QGroupBox("4. Chat RAG e Histórico")
        chat_layout = QVBoxLayout(chat_group)

        ask_row = QHBoxLayout()
        self.txt_question = QLineEdit()
        self.txt_question.setPlaceholderText("Digite uma pergunta para testar o RAG...")
        self.btn_ask = QPushButton("Perguntar ao RAG")
        self.btn_ask.clicked.connect(self._on_ask_rag)
        self.btn_history = QPushButton("Ver Histórico (5)")
        self.btn_history.clicked.connect(self._on_load_history)
        ask_row.addWidget(self.txt_question)
        ask_row.addWidget(self.btn_ask)
        ask_row.addWidget(self.btn_history)

        chat_layout.addLayout(ask_row)
        layout.addWidget(chat_group)

        # 5. Console de Saída / Log
        log_group = QGroupBox("Saída dos Testes")
        log_layout = QVBoxLayout(log_group)
        self.txt_log = QPlainTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setMinimumHeight(180)
        btn_clear = QPushButton("Limpar Log")
        btn_clear.clicked.connect(self.txt_log.clear)
        log_layout.addWidget(self.txt_log)
        log_layout.addWidget(btn_clear)
        layout.addWidget(log_group)

    def _log(self, msg: str) -> None:
        self.txt_log.appendPlainText(msg)

    def _run_async(
        self,
        fn: Callable[[], Any],
        on_success: Callable[[Any], None],
        on_error: Callable[[str], None] | None = None,
    ) -> None:
        worker = TaskWorker(fn, self)
        self._workers.append(worker)

        def _cleanup() -> None:
            if worker in self._workers:
                self._workers.remove(worker)
            worker.deleteLater()

        def _ok(res: Any) -> None:
            _cleanup()
            on_success(res)

        def _err(err_msg: str) -> None:
            _cleanup()
            self._log(f"[ERRO] {err_msg}")
            if on_error:
                on_error(err_msg)
            else:
                QMessageBox.critical(self, "Erro na operação", err_msg)

        worker.finished_ok.connect(_ok)
        worker.finished_err.connect(_err)
        worker.start()

    def _init_container(self) -> None:
        self._log("[INIT] Carregando configurações e serviços...")

        def _build() -> AppContainer:
            return build_services()

        def _done(container: AppContainer) -> None:
            self.container = container
            cfg = container.settings
            self.lbl_config_info.setText(
                f"Supabase: {cfg.supabase_url} | MongoDB: {cfg.mongodb_db_name} | "
                f"Chat: {cfg.chat_model} | Embed: {cfg.embedding_model} ({cfg.vector_dimensions}d)"
            )
            self._log("[INIT] Serviços prontos.")

        self._run_async(_build, _done)

    def _on_auth_mode_changed(self, index: int) -> None:
        is_signup = index == 1
        self.txt_display_name.setEnabled(is_signup)
        if not is_signup:
            self.txt_display_name.clear()

    def _on_test_connections(self) -> None:
        if not self.container:
            return
        c = self.container
        self._log("[TESTE] Verificando MongoDB, Redis, VectorStore e EmbeddingService...")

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
            self._log(f"[CONEXÕES] {res}")

        self._run_async(_run, _ok)

    def _on_auth_submit(self) -> None:
        if not self.container:
            return
        auth = self.container.auth_service
        supabase = self.container.supabase_client

        is_signup = self.combo_auth_mode.currentIndex() == 1
        email = self.txt_email.text().strip()
        password = self.txt_password.text()
        display_name = self.txt_display_name.text().strip()

        if not email or not password:
            QMessageBox.warning(self, "Campos obrigatórios", "Informe e-mail e senha.")
            return

        self._log(f"[AUTH] Executando {'cadastro' if is_signup else 'login'} para '{email}'...")

        def _run() -> dict[str, Any]:
            if is_signup:
                info = auth.sign_up(email, password, display_name=display_name)
            else:
                info = auth.sign_in(email, password)

            user_id: str | None = getattr(auth, "user_id", None)
            access_token: str | None = getattr(auth, "access_token", None)
            if user_id and hasattr(supabase, "set_session"):
                supabase.set_session(user_id, access_token)

            return {"info": info, "user_id": user_id}

        def _ok(res: dict[str, Any]) -> None:
            uid = res.get("user_id")
            if uid:
                self.lbl_active_user.setText(f"user_id ativo: {uid}")
                self.txt_ingest_user_id.setText(str(uid))
            self._log(f"[AUTH OK] {res['info']} | user_id={uid}")

        self._run_async(_run, _ok)

    def _on_browse_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar arquivo para ingestão",
            "",
            "Documentos (*.txt *.md *.pdf);;Todos os arquivos (*.*)",
        )
        if path:
            self.txt_file_path.setText(path)

    def _on_ingest_document(self) -> None:
        if not self.container:
            return
        doc_service = self.container.document_service
        file_path = self.txt_file_path.text().strip().strip('"')
        user_id = self.txt_ingest_user_id.text().strip()
        use_n8n = self.chk_use_n8n.isChecked()

        if not file_path:
            QMessageBox.warning(self, "Arquivo ausente", "Selecione um arquivo para ingerir.")
            return
        if not user_id:
            QMessageBox.warning(self, "user_id obrigatório", "Informe o user_id para ingerir documentos.")
            return

        self._log(f"[INGESTÃO] Enviando '{file_path}' para user_id='{user_id}' (n8n={use_n8n})...")

        def _run() -> dict[str, Any]:
            res = doc_service.ingest_document(file_path, user_id=user_id, use_n8n=use_n8n)
            if isinstance(res, dict):
                return {k: v for k, v in res.items() if k != "raw_text"}
            return {"result": res}

        def _ok(res: dict[str, Any]) -> None:
            self._log(f"[INGESTÃO OK] {res}")

        self._run_async(_run, _ok)

    def _on_ask_rag(self) -> None:
        if not self.container:
            return
        chat_service = self.container.chat_service
        question = self.txt_question.text().strip()
        if not question:
            QMessageBox.warning(self, "Pergunta vazia", "Digite uma pergunta para o RAG.")
            return

        self._log(f"[RAG] Pergunta: {question}")

        def _run() -> dict[str, Any]:
            return chat_service.ask(question)

        def _ok(res: dict[str, Any]) -> None:
            answer = res.get("answer", res) if isinstance(res, dict) else res
            sources = res.get("sources", []) if isinstance(res, dict) else []
            self._log(f"[RAG RESPOSTA] {answer}")
            self._log(f"[RAG FONTES] {len(sources)} fonte(s)")

        self._run_async(_run, _ok)

    def _on_load_history(self) -> None:
        if not self.container:
            return
        history_service = self.container.history_service
        self._log("[HISTÓRICO] Buscando últimos 5 itens...")

        def _run() -> list[Any]:
            return history_service.get_history(limit=5)

        def _ok(items: list[Any]) -> None:
            self._log(f"[HISTÓRICO] {len(items)} item(ns): {items[:2]}")

        self._run_async(_run, _ok)

    def closeEvent(self, event: Any) -> None:
        for w in list(self._workers):
            if w.isRunning():
                w.quit()
                w.wait(1500)
        if self.container:
            self.container.close()
        super().closeEvent(event)


def main() -> None:
    app = QApplication(sys.argv)
    window = DebugTestWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()