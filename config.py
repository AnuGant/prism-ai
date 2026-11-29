from dataclasses import dataclass, field
import os
from pathlib import Path

from dotenv import load_dotenv


DEFAULT_OPENAI_MODEL = "gpt-4.1-mini"


@dataclass(frozen=True)
class Settings:
    openai_api_key: str | None = field(repr=False)
    openai_model: str | None
    openai_base_url: str | None
    tavily_api_key: str | None = field(repr=False)


def load_settings() -> Settings:
    load_dotenv(Path(__file__).with_name(".env"), override=False)
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip() or None,
        openai_model=os.getenv("OPENAI_MODEL", "").strip() or None,
        openai_base_url=os.getenv("OPENAI_BASE_URL", "").strip() or None,
        tavily_api_key=os.getenv("TAVILY_API_KEY", "").strip() or None,
    )
