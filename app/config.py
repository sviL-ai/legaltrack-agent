import os
from functools import lru_cache

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# LangSmith reads os.environ directly, so export .env values into the process.
load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str

    langsmith_tracing: bool = True
    langsmith_api_key: str = ""
    langsmith_project: str = "legaltrack-agent"

    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # raises a clear validation error if a required value is missing


settings = get_settings()

# Make sure tracing vars are visible to the LangSmith client.
os.environ.setdefault("LANGSMITH_TRACING", str(settings.langsmith_tracing).lower())
os.environ.setdefault("LANGSMITH_PROJECT", settings.langsmith_project)
if settings.langsmith_api_key:
    os.environ.setdefault("LANGSMITH_API_KEY", settings.langsmith_api_key)