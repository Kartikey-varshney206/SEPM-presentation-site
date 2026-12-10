from typing import Literal, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    # LLM Configuration
    LLM_PROVIDER: Literal["deterministic", "gemini", "openai", "anthropic"] = "deterministic"
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None

    # Agent runtime configuration
    MAX_RETRIES: int = 2
    AUTO_VERIFY: bool = True
    STRICT_APPROVAL_MODE: bool = True
    DATA_DIR: str = "./data"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
