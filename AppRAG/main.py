from dataclasses import dataclass
import sys, ctypes
from pathlib import Path
from typing import Any

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMainWindow, QMessageBox, QStackedWidget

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
from app.ui.auth_screen import AuthScreen
from app.ui.main_shell import MainShell
from app.workers.base_worker import BaseTaskWorker, report_error


def load_stylesheet(app: QApplication) -> None:
    stylesheet_path = PROJECT_ROOT / "app" / "ui" / "style.qss"

    if stylesheet_path.exists():
        with open(stylesheet_path, "r", encoding="utf-8") as file:
            app.setStyleSheet(file.read())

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
        print("[SHUTDOWN] Encerrando conexões da aplicação...", flush=True)
        try:
            self.mongo.close()
            print("[DB] MongoDB fechado com sucesso.", flush=True)
        except Exception as exc:
            print(f"[ERRO] Falha ao fechar MongoDB: {exc}", flush=True)


def _log_connections_on_startup(container: AppContainer) -> None:
    checks = [
        ("MongoDB", container.mongo, "test_connection"),
        ("Redis", container.redis_client, "test_connection"),
        ("VectorStore", container.vector_store, "ping"),
    ]
    for label, obj, method_name in checks:
        fn = getattr(obj, method_name, None)
        if not callable(fn):
            continue
        try:
            ok = fn()
            print(f"[CONEXÃO] {label}: {'OK' if ok else 'FALHA'}", flush=True)
        except Exception as exc:
            print(f"[ERRO] Falha na conexão {label}: {exc}", flush=True)


def build_services(settings: Settings | None = None) -> AppContainer:
    print("[INIT] Carregando configurações e serviços...", flush=True)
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

    container = AppContainer(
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
    print("[INIT] Serviços instanciados.", flush=True)
    _log_connections_on_startup(container)
    return container


class AppWindow(QMainWindow):
    def __init__(self, container: AppContainer) -> None:
        super().__init__()
        self.container = container
        self._workers: list[BaseTaskWorker] = []

        self.setWindowTitle("AppRAG")
        self.resize(920, 660)

        self.root_stack = QStackedWidget()
        self.setCentralWidget(self.root_stack)

        self.auth_screen = AuthScreen(
            container=self.container,
            workers_list=self._workers,
        )
        self.main_shell = MainShell(
            container=self.container,
            workers_list=self._workers,
        )

        self.root_stack.addWidget(self.auth_screen)
        self.root_stack.addWidget(self.main_shell)

        self.auth_screen.authenticated.connect(self._on_authenticated)
        self.main_shell.logged_out.connect(self._on_logged_out)

        self.root_stack.setCurrentWidget(self.auth_screen)
        print("[UI] Janela principal pronta na tela de autenticação.", flush=True)

    def _on_authenticated(self, user_info: dict[str, Any]) -> None:
        print(f"[AUTH] Login concluído: {user_info.get('email')}", flush=True)
        self.main_shell.set_user(user_info)
        self.root_stack.setCurrentWidget(self.main_shell)

    def _on_logged_out(self) -> None:
        print("[AUTH] Retornando para a tela de autenticação.", flush=True)
        self.auth_screen.reset_form()
        self.root_stack.setCurrentWidget(self.auth_screen)

    def closeEvent(self, event: Any) -> None:
        for worker in list(self._workers):
            if worker.isRunning():
                worker.quit()
                if not worker.wait(5000):
                    worker.terminate()
                    worker.wait(2000)
        self.container.close()
        super().closeEvent(event)


def main() -> None:
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "seuapp.desktop.1.0"
        )

    app = QApplication(sys.argv)
    load_stylesheet(app)

    icon_path = PROJECT_ROOT / "assets" / "icons" / "APP_ICON.png"
    app_icon = QIcon(str(icon_path))

    if not icon_path.exists() or app_icon.isNull():
        print(f"[AVISO] Falha ao carregar ícone: {icon_path}")
    else:
        app.setWindowIcon(app_icon)

    try:
        container = build_services()
    except Exception as exc:
        msg = f"{type(exc).__name__}: {exc}"
        report_error(None, msg, title="Falha ao iniciar serviços")
        QMessageBox.critical(None, "Falha ao iniciar serviços", msg)
        sys.exit(1)

    window = AppWindow(container)
    if not app_icon.isNull():
        window.setWindowIcon(app_icon)

    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()