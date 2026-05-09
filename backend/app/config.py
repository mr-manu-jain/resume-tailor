"""Application configuration.

Local-first defaults. Every value is overridable via environment variables.
No cloud services are required to run.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

MOCK_USER_ID: str = "local_user_001"


class Settings(BaseSettings):
    """Runtime settings.

    All fields are optional; any of them can be supplied via the environment
    or a backend/.env file (see /.env.example).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- LLM providers (optional) ---
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    groq_api_key: str | None = Field(default=None, alias="GROQ_API_KEY")

    # --- Model routing ---
    primary_cheap_model: str = Field(default="gpt-4o-mini", alias="PRIMARY_CHEAP_MODEL")
    primary_rewrite_model: str = Field(
        default="openai/gpt-oss-120b", alias="PRIMARY_REWRITE_MODEL"
    )
    premium_model: str = Field(default="gpt-4o", alias="PREMIUM_MODEL")

    # --- LangSmith ---
    langsmith_tracing: bool = Field(default=False, alias="LANGSMITH_TRACING")
    langsmith_api_key: str | None = Field(default=None, alias="LANGSMITH_API_KEY")
    langsmith_project: str = Field(default="rezoome-local", alias="LANGSMITH_PROJECT")

    # --- Storage ---
    data_dir_override: str | None = Field(default=None, alias="REZOOME_DATA_DIR")

    # --- LaTeX ---
    latex_engine: str | None = Field(default=None, alias="REZOOME_LATEX_ENGINE")
    latex_timeout_seconds: int = Field(default=60, alias="REZOOME_LATEX_TIMEOUT_SECONDS")

    # --- API ---
    api_host: str = Field(default="127.0.0.1", alias="REZOOME_API_HOST")
    api_port: int = Field(default=8787, alias="REZOOME_API_PORT")

    # ---------- Derived helpers ----------

    @property
    def project_root(self) -> Path:
        # backend/app/config.py -> reZOOMe/
        return Path(__file__).resolve().parents[2]

    @property
    def data_dir(self) -> Path:
        if self.data_dir_override:
            return Path(self.data_dir_override).expanduser().resolve()
        return self.project_root / "data"

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def applications_path(self) -> Path:
        return self.data_dir / "applications.json"

    @property
    def rag_path(self) -> Path:
        return self.data_dir / "rag_examples.json"

    @property
    def has_any_llm_key(self) -> bool:
        return bool(self.openai_api_key) or bool(self.groq_api_key)

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.jobs_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
