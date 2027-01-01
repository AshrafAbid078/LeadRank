from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: SecretStr | None = None
    model_directory: Path | None = None
    require_model: bool = False
    app_origin: str = "http://127.0.0.1:3000"
    cookie_secure: bool = True
    session_hours: int = 8
    session_idle_minutes: int = 30
    reset_delivery: str = "disabled"
    reset_local_outbox: Path = Path("../.local/mail")
    resend_api_key: SecretStr | None = None
    reset_sender: str = ""
    reset_owner_email: str = ""
