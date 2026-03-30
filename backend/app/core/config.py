from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache
from pathlib import Path


class Settings(BaseSettings):
    # API Keys - using Field with alias for env variable mapping
    openai_api_key: str = Field(default="", alias="OPENAI_APIKEY")
    pinecone_api_key: str = Field(default="", alias="PINECONE_API_KEY")
    pinecone_index: str = Field(default="quran-ai", alias="PINECONE_INDEX")

    # Models
    model: str = Field(default="gpt-4o-mini", alias="model")
    openai_embedder: str = Field(default="text-embedding-3-small", alias="OPENAI_EMBEDDER")

    # App Settings
    app_name: str = "Qur'an AI Assistant"
    debug: bool = False

    model_config = {
        "env_file": str(Path(__file__).resolve().parent.parent.parent.parent / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
        "populate_by_name": True,
    }


@lru_cache()
def get_settings() -> Settings:
    return Settings()
