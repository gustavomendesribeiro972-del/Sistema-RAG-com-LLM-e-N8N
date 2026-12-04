import html
from typing import Any, Callable, TYPE_CHECKING
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.ui.icons import load_icon
from app.workers.base_worker import BaseTaskWorker, report_error, run_in_worker

if TYPE_CHECKING:
    from main import AppContainer

try:
    import markdown as _markdown_lib
except ImportError:
    _markdown_lib = None


def format_ai_markdown(text: str) -> str:
    content = "" if text is None else str(text)
    if _markdown_lib is not None:
        return _markdown_lib.markdown(
            content,
            extensions=["fenced_code", "tables", "nl2br"],
        )
    # Fallback sem dependência externa caso 'markdown' não esteja instalado
    escaped = html.escape(content)
    return escaped.replace("\n", "<br>")


class MainShell(QWidget):
    logged_out = pyqtSignal()

    def __init__(self, container: "AppContainer", workers_list: list[BaseTaskWorker], on_log: Callable[[str], None] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.container = container
        self._workers = workers_list
        self._log = on_log or (lambda _: None)
        self._user_info: dict[str, Any] = {}
        self._build_ui()

    def _emit_action(self, msg: str) -> None:
        print(msg, flush=True)
        self._log(msg)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Área central ocupando a maior parte da tela (Chat / Histórico / Documentos)
        self.stack = QStackedWidget()
        self.chat_page = self._build_chat_page()
        self.history_page = self._build_history_page()
        self.documents_page = self._build_documents_page()

        self.stack.addWidget(self.chat_page)
        self.stack.addWidget(self.history_page)
        self.stack.addWidget(self.documents_page)
        root.addWidget(self.stack, stretch=1)

        # Barra inferior com: Chat | Histórico | Documentos | Perfil
        bottom_bar = QFrame()
        bottom_bar.setObjectName("bottomNavBar")
        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(16, 8, 16, 8)
        bottom_layout.setSpacing(10)

        self.btn_nav_chat = QPushButton(load_icon("chat"), "Chat")
        self.btn_nav_chat.setCheckable(True)
        self.btn_nav_chat.setChecked(True)
        self.btn_nav_chat.clicked.connect(self._open_chat)

        self.btn_nav_history = QPushButton(load_icon("history"), "Histórico")
        self.btn_nav_history.setCheckable(True)
        self.btn_nav_history.clicked.connect(self._open_history)

        self.btn_nav_docs = QPushButton(load_icon("document"), "Documentos")
        self.btn_nav_docs.setCheckable(True)
        self.btn_nav_docs.clicked.connect(self._open_documents)

        self.btn_nav_profile = QPushButton(load_icon("user"), "Perfil")
        self.btn_nav_profile.clicked.connect(self._open_profile_menu)

        bottom_layout.addWidget(self.btn_nav_chat)
        bottom_layout.addWidget(self.btn_nav_history)
        bottom_layout.addWidget(self.btn_nav_docs)
        bottom_layout.addWidget(self.btn_nav_profile)

        root.addWidget(bottom_bar)

    def _build_chat_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        self.txt_messages = QTextBrowser()
        self.txt_messages.setOpenExternalLinks(True)
        self.txt_messages.setPlaceholderText("Converse aqui...")
        layout.addWidget(self.txt_messages, stretch=1)

        input_row = QHBoxLayout()
        self.txt_prompt = QLineEdit()
        self.txt_prompt.setPlaceholderText("Digite sua mensagem...")
        self.txt_prompt.returnPressed.connect(self._on_send_message)

        self.btn_send = QPushButton(load_icon("send"), "Enviar")
        self.btn_send.clicked.connect(self._on_send_message)

        input_row.addWidget(self.txt_prompt, stretch=1)
        input_row.addWidget(self.btn_send)
        layout.addLayout(input_row)

        return page

    def _build_history_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        header = QHBoxLayout()
        lbl = QLabel("Histórico")
        lbl.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.btn_refresh_history = QPushButton(load_icon("refresh"), "Atualizar")
        self.btn_refresh_history.clicked.connect(self._load_history)
        header.addWidget(lbl)
        header.addStretch()
        header.addWidget(self.btn_refresh_history)

        self.lst_history = QListWidget()
        layout.addLayout(header)
        layout.addWidget(self.lst_history, stretch=1)
        return page

    def _build_documents_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        header = QHBoxLayout()
        self.lbl_docs_title = QLabel("Documentos do Usuário")
        self.lbl_docs_title.setStyleSheet("font-size: 16px; font-weight: bold;")

        self.chk_use_n8n = QCheckBox("Usar n8n")

        self.btn_add_doc = QPushButton(load_icon("plus"), "Adicionar Documento")
        self.btn_add_doc.clicked.connect(self._on_add_document)

        self.btn_refresh_docs = QPushButton(load_icon("refresh"), "Atualizar")
        self.btn_refresh_docs.clicked.connect(self._load_documents)

        self.btn_remove_doc = QPushButton(load_icon("trash"), "Remover Documento")
        self.btn_remove_doc.clicked.connect(self._on_remove_selected_document)

        header.addWidget(self.lbl_docs_title)
        header.addStretch()
        header.addWidget(self.chk_use_n8n)
        header.addWidget(self.btn_add_doc)
        header.addWidget(self.btn_refresh_docs)
        header.addWidget(self.btn_remove_doc)

        self.lst_documents = QListWidget()
        layout.addLayout(header)
        layout.addWidget(self.lst_documents, stretch=1)
        return page

    def _on_add_document(self) -> None:
        user_id = str(self._user_info.get("user_id") or "").strip()
        if not user_id:
            report_error(self, "UUID do usuário não encontrado na sessão.", on_log=self._log, title="Documentos")
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar documento para adicionar",
            "",
            "Documentos (*.txt *.md *.pdf);;Todos os arquivos (*.*)",
        )
        if not file_path:
            return

        use_n8n = self.chk_use_n8n.isChecked()
        doc_service = self.container.document_service
        self.btn_add_doc.setEnabled(False)
        self._emit_action(f"[DOCUMENTOS] Adicionando '{file_path}' para uuid={user_id} (n8n={use_n8n})...")

        def _run() -> Any:
            return doc_service.ingest_document(file_path, user_id=user_id, use_n8n=use_n8n)

        def _ok(res: Any) -> None:
            self.btn_add_doc.setEnabled(True)
            summary = {k: v for k, v in res.items() if k != "raw_text"} if isinstance(res, dict) else res
            self._emit_action(f"[DOCUMENTOS] Documento adicionado com sucesso: {summary}")
            self._load_documents()

        def _err(_: str) -> None:
            self.btn_add_doc.setEnabled(True)

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log, on_error=_err)

    def set_user(self, user_info: dict[str, Any]) -> None:
        self._user_info = dict(user_info or {})
        name = self._user_info.get("name") or "Usuário"
        uid = self._user_info.get("user_id") or "—"
        self.btn_nav_profile.setText(f"Perfil ({name})")
        self.lbl_docs_title.setText(f"Documentos")
        self._emit_action(f"[SESSÃO] Usuário ativo: {name} | uuid={uid}")
        self._open_chat()

    def _set_nav_active(self, active: str) -> None:
        self.btn_nav_chat.setChecked(active == "chat")
        self.btn_nav_history.setChecked(active == "history")
        self.btn_nav_docs.setChecked(active == "docs")

    def _open_chat(self) -> None:
        self._set_nav_active("chat")
        self.stack.setCurrentWidget(self.chat_page)
        self._emit_action("[UI] Tela ativa: Chat")

    def _open_history(self) -> None:
        self._set_nav_active("history")
        self.stack.setCurrentWidget(self.history_page)
        self._emit_action("[UI] Tela ativa: Histórico")
        self._load_history()

    def _open_documents(self) -> None:
        self._set_nav_active("docs")
        self.stack.setCurrentWidget(self.documents_page)
        self._emit_action("[UI] Tela ativa: Documentos")
        self._load_documents()

    def _on_send_message(self) -> None:
        question = self.txt_prompt.text().strip()
        if not question:
            return

        self.txt_prompt.clear()
        self.btn_send.setEnabled(False)
        safe_question = html.escape(question).replace("\n", "<br>")
        self.txt_messages.moveCursor(self.txt_messages.textCursor().MoveOperation.End)
        self.txt_messages.insertHtml(f"<p><b>Você:</b> {safe_question}</p>")
        self.txt_messages.insertHtml("<br>")
        self._emit_action(f"[RAG] Enviando pergunta: {question}")

        chat_service = self.container.chat_service

        def _run() -> dict[str, Any]:
            res = chat_service._ask_with_retry(question)
            if isinstance(res, dict) and res.get("error"):
                raise RuntimeError(str(res["error"]))
            return res

        def _ok(res: dict[str, Any]) -> None:
            self.btn_send.setEnabled(True)
            answer = res.get("answer", res) if isinstance(res, dict) else res
            if answer is None or str(answer).strip() == "":
                report_error(self, "O RAG retornou uma resposta vazia.", on_log=self._log, title="Erro no RAG")
                return
            rendered_answer = format_ai_markdown(str(answer))
            self.txt_messages.moveCursor(self.txt_messages.textCursor().MoveOperation.End)
            self.txt_messages.insertHtml(f"<div><b>Assistente:</b><br>{rendered_answer}</div><br>")
            self._emit_action("[RAG] Resposta recebida com sucesso.")

        def _err(_: str) -> None:
            self.btn_send.setEnabled(True)

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log, on_error=_err)

    def _load_history(self) -> None:
        history_service = self.container.history_service
        self.lst_history.clear()
        self._emit_action("[HISTÓRICO] Carregando histórico...")

        def _run() -> list[Any]:
            return history_service.get_history(limit=20)

        def _ok(items: list[Any]) -> None:
            self.lst_history.clear()
            if not items:
                self.lst_history.addItem("Nenhum registro no histórico.")
                self._emit_action("[HISTÓRICO] Nenhum item encontrado.")
                return
            for item in items:
                self.lst_history.addItem(str(item))
            self._emit_action(f"[HISTÓRICO] {len(items)} item(ns) carregado(s).")

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log)

    def _fetch_documents_for_user(self, user_id: str) -> list[dict[str, Any]]:
        doc_svc = self.container.document_service
        supa = self.container.supabase_client

        for obj, method_name in (
            (doc_svc, "list_documents"),
            (doc_svc, "get_user_documents"),
            (supa, "list_documents"),
            (supa, "get_documents_by_user"),
        ):
            fn = getattr(obj, method_name, None)
            if callable(fn):
                data = fn(user_id)
                if data is None:
                    return []
                if isinstance(data, list):
                    return [item for item in data if isinstance(item, dict)]
                if isinstance(data, tuple):
                    return [item for item in data if isinstance(item, dict)]
                raise TypeError(f"Retorno inesperado ao listar documentos: {type(data).__name__}")

        raise AttributeError(
            "Nenhum método de listagem de documentos encontrado em DocumentService ou SupabaseClient."
        )

    def _delete_document_for_user(self, doc_id: str, user_id: str) -> Any:
        doc_svc = self.container.document_service
        supa = self.container.supabase_client

        for obj, method_name in (
            (doc_svc, "delete_document"),
            (doc_svc, "remove_document"),
            (supa, "delete_document"),
            (supa, "remove_document"),
        ):
            fn = getattr(obj, method_name, None)
            if callable(fn):
                try:
                    return fn(doc_id, user_id=user_id)
                except TypeError:
                    return fn(doc_id)

        raise AttributeError(
            "Nenhum método de remoção de documento encontrado em DocumentService ou SupabaseClient."
        )

    def _load_documents(self) -> None:
        user_id = str(self._user_info.get("user_id") or "").strip()
        if not user_id:
            report_error(self, "UUID do usuário não encontrado na sessão.", on_log=self._log, title="Documentos")
            return

        self.lst_documents.clear()
        self._emit_action(f"[DOCUMENTOS] Buscando documentos para uuid={user_id}...")

        def _run() -> list[dict[str, Any]]:
            return self._fetch_documents_for_user(user_id)

        def _ok(docs: list[dict[str, Any]]) -> None:
            self.lst_documents.clear()
            if not docs:
                self.lst_documents.addItem("Nenhum documento registrado para este usuário.")
                self._emit_action(f"[DOCUMENTOS] 0 documento(s) para uuid={user_id}.")
                return

            for doc in docs:
                if isinstance(doc, dict):
                    doc_id = str(doc.get("document_id") or doc.get("id") or "")
                    file_name = str(doc.get("file_name") or doc.get("name") or doc_id or "Documento")
                    status = str(doc.get("status") or "")
                    label = f"{file_name}  |  id: {doc_id}" + (f"  |  status: {status}" if status else "")
                    item = QListWidgetItem(label)
                    item.setData(256, doc_id)
                else:
                    item = QListWidgetItem(str(doc))
                    item.setData(256, str(doc))
                self.lst_documents.addItem(item)

            self._emit_action(f"[DOCUMENTOS] {len(docs)} documento(s) carregado(s) para uuid={user_id}.")

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log)

    def _on_remove_selected_document(self) -> None:
        user_id = str(self._user_info.get("user_id") or "").strip()
        current = self.lst_documents.currentItem()
        if not current:
            QMessageBox.warning(self, "Seleção necessária", "Selecione um documento para remover.")
            return

        doc_id = str(current.data(256) or "").strip()
        if not doc_id:
            report_error(self, "Não foi possível identificar o ID do documento selecionado.", on_log=self._log)
            return

        confirm = QMessageBox.question(
            self,
            "Remover documento",
            f"Deseja remover o documento '{current.text()}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        self._emit_action(f"[DOCUMENTOS] Removendo documento id={doc_id} (uuid={user_id})...")

        def _run() -> Any:
            return self._delete_document_for_user(doc_id, user_id)

        def _ok(_: Any) -> None:
            self._emit_action(f"[DOCUMENTOS] Documento removido: id={doc_id}")
            self._load_documents()

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log)

    def _open_profile_menu(self) -> None:
        menu = QMenu(self)

        name = self._user_info.get("name") or "—"
        email = self._user_info.get("email") or "—"
        user_id = self._user_info.get("user_id") or "—"

        info_name = QAction(load_icon("user"), f"Nome: {name}", menu)
        info_name.setEnabled(False)

        info_email = QAction(f"E-mail: {email}", menu)
        info_email.setEnabled(False)

        info_id = QAction(f"UUID: {user_id}", menu)
        info_id.setEnabled(False)

        logout_action = QAction(load_icon("logout"), "Deseja fazer o logout?", menu)
        logout_action.triggered.connect(self._ask_logout_confirmation)

        menu.addAction(info_name)
        menu.addAction(info_email)
        menu.addAction(info_id)
        menu.addSeparator()
        menu.addAction(logout_action)

        menu.exec(self.btn_nav_profile.mapToGlobal(self.btn_nav_profile.rect().topLeft()))

    def _ask_logout_confirmation(self) -> None:
        choice = QMessageBox.question(
            self,
            "Logout",
            "Deseja fazer o logout?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if choice != QMessageBox.StandardButton.Yes:
            self._emit_action("[AUTH] Logout cancelado pelo usuário.")
            return

        auth = self.container.auth_service
        supabase = self.container.supabase_client
        self._emit_action("[AUTH] Encerrando sessão via sign_out()...")

        def _run() -> dict[str, Any]:
            res = auth.sign_out()
            if hasattr(supabase, "clear_session"):
                supabase.clear_session()
            return res

        def _ok(_: dict[str, Any]) -> None:
            self._user_info = {}
            self.txt_messages.clear()
            self.lst_history.clear()
            self.lst_documents.clear()
            self._emit_action("[AUTH] Sessão encerrada com sucesso.")
            self.logged_out.emit()

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log)