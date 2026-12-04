import sys, re
from pathlib import Path
from typing import Any, cast

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from supabase import Client, create_client
from app.config import get_settings

#SignUp Treatment:
from supabase_auth.types import SignUpWithEmailAndPasswordCredentials

#Handles login, sign-up, and session state via Supabase Auth.
class AuthService:
    def __init__(self, url: str | None = None, anon_key: str | None = None):
        cfg = get_settings()
        self.url = (url or cfg.supabase_url).strip()
        # Use SUPABASE_ANON_KEY if available; falls back to configured supabase_key
        env_anon = getattr(cfg, "supabase_anon_key", "") or ""
        self.anon_key = (anon_key or env_anon or cfg.supabase_key).strip()

        if not self.url or not self.anon_key:
            raise ValueError("Supabase URL and key must be configured in config.env.")

        self._client: Client = create_client(self.url, self.anon_key)
        self._user_id: str | None = None
        self._email: str | None = None
        self._access_token: str | None = None
        self._refresh_token: str | None = None

    @property
    def is_authenticated(self) -> bool:
        return bool(self._user_id and self._access_token)

    @property
    def user_id(self) -> str | None:
        return self._user_id

    @property
    def email(self) -> str | None:
        return self._email

    @property
    def access_token(self) -> str | None:
        return self._access_token

    def _validate_password(self, password: str) -> None:
        pattern = r"^(?=.*[A-Z])(?=.*[a-z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$"

        if not isinstance(password, str) or not re.match(pattern, password):
            raise ValueError(
                "Senha inválida: mínimo de 8 caracteres, "
                "com maiúscula, minúscula, número e caractere especial."
            )

    def sign_in(self, email: str, password: str) -> dict[str, Any]:
        res = self._client.auth.sign_in_with_password({"email": email.strip(), "password": password})

        user = getattr(res, "user", None)
        session = getattr(res, "session", None)
        if not user or not session:
            raise RuntimeError("Falha ao autenticar no Supabase.")

        self._user_id = str(user.id)
        self._email = user.email
        self._access_token = session.access_token
        self._refresh_token = session.refresh_token
        return {"user_id": self._user_id, "email": self._email}

    def sign_up(self, email: str, password: str, display_name: str) -> dict[str, Any]:
        clean_email = email.strip()
        clean_name = (display_name.strip() if isinstance(display_name, str) else "")

        if not clean_name:
            raise ValueError("O nome de usuário é obrigatório.")
        if not clean_email:
            raise ValueError("O e-mail é obrigatório.")
        if not password:
            raise ValueError("A senha é obrigatória.")

        credentials = cast(
            SignUpWithEmailAndPasswordCredentials,
            {
                "email": clean_email,
                "password": password,
                "options": {
                    "data": {
                        "display_name": clean_name
                    }
                } if clean_name else {}
            }
        )

        res = self._client.auth.sign_up(credentials)
        user = getattr(res, "user", None)
        session = getattr(res, "session", None)

        self._user_id = str(user.id) if user else None
        self._email = user.email if user else clean_email
        self._access_token = (session.access_token if session else None)
        self._refresh_token = (session.refresh_token if session else None)

        return {
            "user_id": self._user_id,
            "email": self._email,
            "display_name": clean_name or None,
            "has_session": session is not None,
            "access_token": self._access_token
        }

    def sign_out(self) -> dict[str, Any]:
        try:
            self._client.auth.sign_out()
        finally:
            self._user_id = None
            self._email = None
            self._access_token = None
            self._refresh_token = None
        return {"signed_out": True}