import os
import secrets
from pathlib import Path
from pydantic import ConfigDict
from pydantic_settings import BaseSettings


def _get_data_dir() -> Path:
    env_dir = os.environ.get("MAMA_DATA_DIR")
    if env_dir:
        p = Path(env_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p
    if os.name == "nt":
        p = Path("C:/MamaMurliwala_Data")
        p.mkdir(parents=True, exist_ok=True)
        return p
    return Path(__file__).resolve().parent.parent.parent


DATA_DIR = _get_data_dir()


def _get_or_create_secret_key() -> str:
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    key_file = DATA_DIR / ".secret_key"
    if key_file.exists():
        return key_file.read_text().strip()
    new_key = secrets.token_urlsafe(32)
    key_file.write_text(new_key)
    return new_key


def _get_default_db_url() -> str:
    db_path = (DATA_DIR / "attendance.db").as_posix()
    return f"sqlite:///{db_path}"


class Settings(BaseSettings):
    APP_NAME: str = "Mama Murliwala — Attendance & Payroll"
    DATABASE_URL: str = os.environ.get("DATABASE_URL") or _get_default_db_url()
    SECRET_KEY: str = _get_or_create_secret_key()
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12  # 12 hours
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    model_config = ConfigDict(env_file=".env")


settings = Settings()
