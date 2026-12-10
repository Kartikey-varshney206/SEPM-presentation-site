"""Application configuration for NammaRelay backend."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


class Settings(BaseSettings):
    """Environment-backed runtime settings for NammaRelay."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "NammaRelay Transport Coordination Agent"
    app_version: str = "1.0.0"

    # NVIDIA NIM Brain & Gateway
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"

    brain_model: str = "nvidia/nemotron-3-ultra-550b-a55b"
    tool_model: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    worker_model: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    embed_model: str = "nvidia/nemotron-3.5-embed-1b"
    guard_topic_model: str = "nvidia/nemotron-3.5-bolt-e4b"
    guard_safety_model: str = "nvidia/llama-3.1-nemotron-safety-guard-8b-v3"
    translate_model: str = "nvidia/riva-translate-4b-instruct-v2"

    # Google Maps Platform
    google_maps_api_key: str = ""

    # Optional external integrations
    tavily_api_key: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    redis_url: str = ""
    e2b_api_key: str = ""
    openrouter_api_key: str = ""
    openroute_api_key: str = ""
    openrouteservice_api_key: str = ""
    ollama_base_url: str = ""

    # Local storage paths
    sqlite_path: str = str(DATA_DIR / "nammarelay.db")
    chroma_path: str = str(DATA_DIR / "chroma_db")

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
DATA_DIR.mkdir(parents=True, exist_ok=True)
