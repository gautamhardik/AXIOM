import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Agent & LLM Settings
    AGENT_MODE: str = "fallback"  # 'llm' or 'fallback'

    @property
    def current_agent_mode(self) -> str:
        return os.environ.get("AGENT_MODE", self.AGENT_MODE)

    GEMINI_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "nvidia/nemotron-3-super-120b-a12b:free"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    NVIDIA_API_KEY: str = ""
    NVIDIA_MODEL: str = "nvidia/llama-3.1-nemotron-70b-instruct"
    TIMEOUT_SECONDS: int = 15

    # Paths
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    DATA_DIR: str = os.path.join(BASE_DIR, "data")
    DB_PATH: str = os.path.join(DATA_DIR, "olist.db")
    DASHBOARD_DB_PATH: str = os.path.join(DATA_DIR, "dashboard.db")
    SCHEMA_PATH: str = os.path.join(BASE_DIR, "backend", "db", "schema.sql")

    # Bootstrap Settings
    DATASET_URL: str = "https://raw.githubusercontent.com/olist/brazilian-ecommerce/master/data.zip"
    DATASET_SHA256: str = "" # To be verified and frozen

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

settings = Settings()
