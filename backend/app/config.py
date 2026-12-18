"""Configuration loaded from environment variables or defaults."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Application settings for Person B's FastAPI backend."""

    app_name: str = "FinDiligence Multi-Agent API"
    cors_origins: str = "http://localhost:3000"
    sec_user_agent: str = "FinDiligenceStudentProject/1.0 (student@example.com)"
    ai_engine_mode: str = "demo"  # "demo" (portfolio/UI mode) or "local_langgraph" (Ollama AI)

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
