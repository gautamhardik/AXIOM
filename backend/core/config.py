"""Application settings, read from environment variables or a local ``.env`` file."""

from __future__ import annotations

from functools import cached_property
from pathlib import Path

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class LLMProvider(BaseModel):
    """One OpenAI-compatible chat-completions endpoint."""

    name: str
    base_url: str
    api_key: str
    model: str


# Known OpenAI-compatible endpoints. A provider is used only when its key is set.
_PROVIDER_ENDPOINTS = {
    "nvidia": "https://integrate.api.nvidia.com/v1",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # "auto": use an LLM when a provider key is configured, otherwise run fully offline.
    # "offline": never call an LLM, even if keys are present.
    AGENT_MODE: str = "auto"

    NVIDIA_API_KEY: str = ""
    NVIDIA_MODEL: str = "meta/llama-3.3-70b-instruct"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "meta-llama/llama-3.3-70b-instruct"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    # Any other OpenAI-compatible endpoint (local vLLM, Ollama, etc.).
    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""
    # Comma-separated order in which configured providers are tried.
    LLM_PROVIDER_ORDER: str = "custom,groq,nvidia,gemini,openrouter"
    LLM_TIMEOUT_SECONDS: float = 12.0

    DATA_DIR: Path = BASE_DIR / "data"
    DB_FILENAME: str = "olist.db"
    APP_DB_FILENAME: str = "app.db"
    # Postgres URL for conversation turns and pins (e.g. Neon). Empty: SQLite file in DATA_DIR.
    # POSTGRES_URL is the name some hosting integrations use; DATABASE_URL wins when both are set.
    DATABASE_URL: str = ""
    POSTGRES_URL: str = ""

    # Comma-separated list of allowed browser origins for cross-origin calls.
    # Empty means same-origin only (the bundled frontend needs nothing else).
    CORS_ORIGINS: str = ""
    RATE_LIMIT_PER_MINUTE: int = 60
    # Trust X-Forwarded-For for client IPs (enable only behind a reverse proxy you control).
    TRUST_PROXY_HEADERS: bool = False
    SESSION_TTL_DAYS: int = 30
    WARM_UP: bool = True  # run the start-screen questions once at startup

    @property
    def db_path(self) -> Path:
        return Path(self.DATA_DIR) / self.DB_FILENAME

    @property
    def database_url(self) -> str:
        return self.DATABASE_URL or self.POSTGRES_URL

    @property
    def app_db_path(self) -> Path:
        return Path(self.DATA_DIR) / self.APP_DB_FILENAME

    @property
    def raw_dir(self) -> Path:
        return Path(self.DATA_DIR) / "raw"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @cached_property
    def llm_providers(self) -> list[LLMProvider]:
        if self.AGENT_MODE.lower() in {"offline", "fallback"}:
            return []
        available: dict[str, LLMProvider] = {}
        if self.LLM_BASE_URL and self.LLM_MODEL:
            available["custom"] = LLMProvider(
                name="custom", base_url=self.LLM_BASE_URL.rstrip("/"), api_key=self.LLM_API_KEY, model=self.LLM_MODEL
            )
        for name, url in _PROVIDER_ENDPOINTS.items():
            key = getattr(self, f"{name.upper()}_API_KEY")
            if key:
                available[name] = LLMProvider(name=name, base_url=url, api_key=key, model=getattr(self, f"{name.upper()}_MODEL"))
        order = [p.strip() for p in self.LLM_PROVIDER_ORDER.split(",") if p.strip()]
        ordered = [available[p] for p in order if p in available]
        ordered += [p for n, p in available.items() if n not in order]
        return ordered


settings = Settings()
