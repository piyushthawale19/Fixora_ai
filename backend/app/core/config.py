from datetime import date, datetime, timedelta
from functools import lru_cache
import os
from pathlib import Path
from typing import List, Optional
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
_BACKEND_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(_BACKEND_ENV), str(_ROOT_ENV)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Fixora — AI-Powered Repair Operations"
    APP_ENV: str = "development"
    APP_TIMEZONE: str = "Asia/Kolkata"
    FIXED_DEMO_DATE: Optional[str] = None

    # Security
    JWT_SECRET_KEY: str = "dev-only-change-in-env-secret-key-at-least-32-bytes"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"  # Use "none" (with COOKIE_SECURE=true) for cross-site Vercel -> Render cookies
    COOKIE_NAME: str = "fixora_access_token"

    # Seed admin (only read by seed script, never exposed by API or frontend)
    DEMO_ADMIN_EMAIL: str = "admin@fixora.demo"
    DEMO_ADMIN_PASSWORD: str = "FixoraDemo@2026"
    DEMO_ADMIN_NAME: str = "Aarav Mehta"

    # Databases
    DATABASE_URL: str = "postgresql+psycopg2://fixora:fixora_dev_password@localhost:5432/fixora_ops"
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "fixora_ai"
    ALLOW_MEMORY_MONGO_FALLBACK: bool = True

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,https://fixora-ai-o569.vercel.app"
    FRONTEND_URL: Optional[str] = "https://fixora-ai-o569.vercel.app"
    VERCEL_PREVIEW_ORIGIN_REGEX: Optional[str] = None

    # LLM & RAG
    LLM_PROVIDER: str = "mock"  # mock | ollama | openai
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    # LangSmith
    LANGSMITH_TRACING: bool = False
    LANGSMITH_ENDPOINT: str = "https://aws.api.smith.langchain.com"
    LANGSMITH_API_KEY: Optional[str] = None
    LANGSMITH_PROJECT: str = "fixora-repair-ops"
    LANGSMITH_AGENT_ID: str = "fixora-repair-ops"
    LANGSMITH_AGENT_ENVIRONMENT: str = "local"

    @property
    def cors_origin_list(self) -> List[str]:
        origins: List[str] = []
        for raw in self.CORS_ORIGINS.split(","):
            cleaned = raw.strip().rstrip("/")
            if cleaned and cleaned != "*" and cleaned not in origins:
                origins.append(cleaned)
        if self.FRONTEND_URL:
            fe = self.FRONTEND_URL.strip().rstrip("/")
            if fe and fe != "*" and fe not in origins:
                origins.append(fe)
        return origins

    @property
    def effective_cookie_samesite(self) -> str:
        val = (self.COOKIE_SAMESITE or "lax").strip().lower()
        if (os.environ.get("RENDER") or self.APP_ENV.lower() == "production") and val == "lax":
            return "none"
        if val in ("lax", "strict", "none"):
            return val
        return "lax"

    @property
    def effective_cookie_secure(self) -> bool:
        # Browsers require Secure=True whenever SameSite=None
        return bool(self.COOKIE_SECURE or self.effective_cookie_samesite == "none")

    def get_business_today(self) -> date:
        tz = ZoneInfo(self.APP_TIMEZONE)
        return datetime.now(tz).date()

    def get_service_date(self) -> date:
        """Returns configured FIXED_DEMO_DATE or tomorrow in Asia/Kolkata."""
        if self.FIXED_DEMO_DATE and self.FIXED_DEMO_DATE.strip():
            return date.fromisoformat(self.FIXED_DEMO_DATE.strip())
        return self.get_business_today() + timedelta(days=1)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if (
        settings.APP_ENV.lower() == "production"
        and settings.JWT_SECRET_KEY == "dev-only-change-in-env-secret-key-at-least-32-bytes"
    ):
        raise RuntimeError("JWT_SECRET_KEY must be set to a strong random secret in production.")
    return settings

