"""
Central application configuration.
All values are read from environment variables (see backend/.env.example).
Nothing sensitive is hard-coded.
"""
import logging
import secrets
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


PUBLIC_SECRETS = {"", "change_this_super_secret_key_in_production"}  # the second was printed in this repository


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    DATABASE_URL: str = "postgresql+psycopg2://civicai:civicai@localhost:5432/civicai"
    USE_SQLITE: bool = True
    SQLITE_PATH: str = "./civicai.db"

    # Auth
    JWT_SECRET: str = ""  # see signing_secret()
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60  # signed out after this long without activity
    SESSION_MAX_HOURS: int = 12            # signed out after this long in any case
    LOGIN_MAX_FAILURES: int = 5            # wrong passwords for one email from one address; 5 times this from all addresses
    LOGIN_MAX_FAILURES_PER_ADDRESS: int = 100  # across all emails; 0 = off (needed when a proxy hides addresses)
    LOGIN_WINDOW_MINUTES: int = 15
    REQUESTS_PER_HOUR_PER_ADDRESS: int = 30    # registrations, and reset requests; 0 = off
    RESET_LINK_MINUTES: int = 30

    # Email, for password reset links. Without it, an administrator creates the link.
    APP_URL: str = "http://localhost:5173"  # where people open the app
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    SMTP_STARTTLS: bool = True

    # AI
    AI_MODE: str = "demo"  # demo | live
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash"  # set GEMINI_MODEL in .env to switch models

    # Storage
    STORAGE_PROVIDER: str = "local"  # local | supabase
    LOCAL_UPLOAD_DIR: str = "../uploads"
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_KEY: str = ""
    SUPABASE_BUCKET: str = "civicai-uploads"

    # Deadlines (hours) - configurable defaults, overridden at runtime by SystemSetting table
    ACKNOWLEDGEMENT_DEADLINE_HOURS: float = 6
    CRITICAL_RESOLUTION_HOURS: float = 12
    HIGH_RESOLUTION_HOURS: float = 24
    MEDIUM_RESOLUTION_HOURS: float = 48
    LOW_RESOLUTION_HOURS: float = 72

    # Duplicate detection
    TEXT_SIMILARITY_THRESHOLD: float = 0.70
    DUPLICATE_RADIUS_METERS: float = 100

    # Scheduler
    SCHEDULER_INTERVAL_MINUTES: float = 1

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


def signing_secret(s: Settings) -> str:
    """The key that signs logins. Anyone who knows it can sign in as anyone, so a public one is never used."""
    if s.JWT_SECRET not in PUBLIC_SECRETS and len(s.JWT_SECRET) >= 32:
        return s.JWT_SECRET
    problem = "JWT_SECRET is not set to a private value of at least 32 characters. Create one with: openssl rand -hex 32"
    if not s.USE_SQLITE:
        raise SystemExit(problem)
    logging.getLogger("civicai").warning("%s. Using a temporary one: everyone is signed out when the server restarts.", problem)
    return secrets.token_hex(32)


@lru_cache
def get_settings() -> "Settings":
    s = Settings()
    s.JWT_SECRET = signing_secret(s)
    return s
