"""Configuration and settings."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    llama_base_url: str = "http://localhost:8080"
    llm_model: str = "local-model"
    repo_path: str = "."
    max_context_snippets: int = 8
    snippet_surrounding_lines: int = 5
    default_context_turns: int = 4
    request_timeout: int = 60
    db_path: str = ""

    class Config:
        env_prefix = ""
        env_file = ".env"
        env_file_encoding = "utf-8"


_settings: Settings | None = None


def get_settings() -> Settings:
    """Return cached settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
