from typing import Any, Callable, TYPE_CHECKING
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.workers.base_worker import BaseTaskWorker, run_in_worker

if TYPE_CHECKING:
    from main import AppContainer

class AuthScreen(QWidget):
    authenticated = pyqtSignal(dict)  # emmits the user_id
    def __init__(self, container: "AppContainer", workers_list: list[BaseTaskWorker], on_log: Callable[[str], None] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.container = container
        self._workers = workers_list
        self._log = on_log or (lambda _: None)
        self._mode: str = "login"  # "login" ou "signup"
        self._build_ui()
        self._apply_mode("login")

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 24, 32, 24)
        outer.addStretch()

        card = QFrame()
        card.setObjectName("authCard")
        card.setMaximumWidth(420)
        layout = QVBoxLayout(card)
        layout.setSpacing(12)

        # Dois botões acima do título (Login / Cadastro)
        top_tabs = QHBoxLayout()
        top_tabs.setSpacing(8)
        self.btn_tab_login = QPushButton("Login")
        self.btn_tab_login.setCheckable(True)
        self.btn_tab_login.clicked.connect(lambda: self._apply_mode("login"))

        self.btn_tab_signup = QPushButton("Cadastro")
        self.btn_tab_signup.setCheckable(True)
        self.btn_tab_signup.clicked.connect(lambda: self._apply_mode("signup"))

        top_tabs.addWidget(self.btn_tab_login)
        top_tabs.addWidget(self.btn_tab_signup)
        layout.addLayout(top_tabs)

        # Título dinâmico
        self.lbl_title = QLabel("Entrar na conta")
        self.lbl_title.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(self.lbl_title)

        # Campos de autenticação
        self.lbl_name = QLabel("Nome")
        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText("Seu nome")
        layout.addWidget(self.lbl_name)
        layout.addWidget(self.txt_name)

        self.lbl_email = QLabel("E-mail")
        self.txt_email = QLineEdit()
        self.txt_email.setPlaceholderText("voce@exemplo.com")
        layout.addWidget(self.lbl_email)
        layout.addWidget(self.txt_email)

        self.lbl_password = QLabel("Senha")
        self.txt_password = QLineEdit()
        self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_password.setPlaceholderText("Sua senha")
        self.txt_password.returnPressed.connect(self._on_submit)
        layout.addWidget(self.lbl_password)
        layout.addWidget(self.txt_password)

        # Botão principal (Entrar / Cadastrar)
        self.btn_submit = QPushButton("Entrar")
        self.btn_submit.setMinimumHeight(38)
        self.btn_submit.clicked.connect(self._on_submit)
        layout.addWidget(self.btn_submit)

        center_row = QHBoxLayout()
        center_row.addStretch()
        center_row.addWidget(card)
        center_row.addStretch()

        outer.addLayout(center_row)
        outer.addStretch()

    def _apply_mode(self, mode: str) -> None:
        self._mode = mode
        is_signup = mode == "signup"

        self.btn_tab_login.setChecked(not is_signup)
        self.btn_tab_signup.setChecked(is_signup)

        self.lbl_title.setText("Criar conta" if is_signup else "Entrar na conta")
        self.lbl_name.setVisible(is_signup)
        self.txt_name.setVisible(is_signup)
        if not is_signup:
            self.txt_name.clear()

        self.btn_submit.setText("Cadastrar" if is_signup else "Entrar")

    def reset_form(self) -> None:
        self.txt_password.clear()
        self.txt_name.clear()
        self._apply_mode("login")

    def _on_submit(self) -> None:
        auth = self.container.auth_service
        supabase = self.container.supabase_client

        email = self.txt_email.text().strip()
        password = self.txt_password.text()
        display_name = self.txt_name.text().strip()

        if not email or not password:
            QMessageBox.warning(self, "Campos obrigatórios", "Preencha e-mail e senha.")
            return

        if self._mode == "signup" and not display_name:
            QMessageBox.warning(self, "Nome obrigatório", "Informe seu nome para cadastrar.")
            return

        self.btn_submit.setEnabled(False)

        def _run() -> dict[str, Any]:
            if self._mode == "signup":
                raw_info = auth.sign_up(email, password, display_name=display_name)
            else:
                raw_info = auth.sign_in(email, password)

            user_id = getattr(auth, "user_id", None)
            access_token = getattr(auth, "access_token", None)
            if user_id and hasattr(supabase, "set_session"):
                supabase.set_session(user_id, access_token)

            resolved_name = display_name
            if isinstance(raw_info, dict):
                resolved_name = (
                    resolved_name
                    or raw_info.get("display_name")
                    or raw_info.get("name")
                    or (raw_info.get("user_metadata") or {}).get("display_name")
                )

            return {
                "user_id": user_id,
                "email": email,
                "name": resolved_name or email.split("@")[0],
            }

        def _ok(user_info: dict[str, Any]) -> None:
            self.btn_submit.setEnabled(True)
            self.txt_password.clear()
            self._log(f"[AUTH] Sessão iniciada para {user_info.get('email')}")
            self.authenticated.emit(user_info)

        def _err(_: str) -> None:
            self.btn_submit.setEnabled(True)

        run_in_worker(self, self._workers, _run, _ok, on_log=self._log, on_error=_err)