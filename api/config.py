from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore", hide_input_in_errors=True)

    @model_validator(mode="before")
    @classmethod
    def development_runtime_key(cls, values):
        # A missing or empty mandatory variable must fail (DEP-04). Only the
        # explicit development mode uses the persistent key created by bootstrap.
        if values.get("secret_key") == "generate":
            if values.get("env", "development") != "development":
                raise ValueError("Production requires an explicit SECRET_KEY of at least 32 characters")
            path = Path("/data/secrets/jwt-key")
            if not path.is_file():
                raise ValueError("Run development bootstrap first or set a real SECRET_KEY of at least 32 characters")
            values["secret_key"] = path.read_text().strip()
        return values

    database_url: str
    secret_key: str = Field(min_length=32)
    access_token_minutes: int = Field(default=15, ge=1, le=15)
    env: Literal["development", "production"] = "development"
    frontend_origin: str = "http://localhost:3000"
    graphql_introspection: bool = True
    admin_email: str = ""
    admin_password: str = ""
    ai_mode: Literal["mock", "live"] = "mock"
    ai_provider: Literal["openai", "anthropic"] = "openai"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_provider: Literal["auto", "local", "openai"] = "auto"
    embedding_dimensions: int = Field(default=256, ge=64, le=3072)
    search_min_score: float = Field(default=0.10, ge=0, le=1)
    video_dir: Path = Path("/data/videos")
    max_video_mb: int = Field(default=50, ge=1, le=500)


settings = Settings()
