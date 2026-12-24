from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.

• Tone: helpful, factual, concise.

• Only answer using the uploaded docs.

• Max 5 bullet points; else link to the doc.

• Cite up to 3 "Article URL:" lines per reply."""

@dataclass(frozen=True)
class Settings:
    api_key: str
    file_search_store_name: str
    file_search_store_display_name: str
    embedding_model: str
    gemini_model: str
    zendesk_base_url: str
    zendesk_locale: str
    max_articles: int
    articles_dir: Path
    request_timeout_seconds: int
    max_retries: int
    max_tokens_per_chunk: int = 300
    max_overlap_tokens: int = 50

def _parse_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}.") from exc
    if value < minimum:
        raise ValueError(f"Environment variable {name} must be >= {minimum}, got {value}.")
    return value

def load_settings(require_api_key: bool = True) -> Settings:
    load_dotenv(override=False)

    api_key = (os.getenv("API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    if require_api_key and not api_key:
        raise ValueError(
            "Missing Gemini API key. Set API_KEY (or GEMINI_API_KEY) in the environment or .env file."
        )

    base_url = (os.getenv("ZENDESK_BASE_URL") or "https://support.optisigns.com").strip().rstrip("/")
    locale = (os.getenv("ZENDESK_LOCALE") or "en-us").strip().lower()
    articles_dir = Path((os.getenv("ARTICLES_DIR") or "data/articles").strip())

    return Settings(
        api_key=api_key,
        file_search_store_name=(os.getenv("FILE_SEARCH_STORE_NAME") or "").strip(),
        file_search_store_display_name=(
            os.getenv("FILE_SEARCH_STORE_DISPLAY_NAME") or "kb-helpdesk-store"
        ).strip(),
        embedding_model=(os.getenv("EMBEDDING_MODEL") or "models/gemini-embedding-001").strip(),
        gemini_model=(os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip(),
        zendesk_base_url=base_url,
        zendesk_locale=locale,
        max_articles=_parse_int("MAX_ARTICLES", default=50, minimum=1),
        articles_dir=articles_dir,
        request_timeout_seconds=_parse_int("REQUEST_TIMEOUT_SECONDS", default=20, minimum=1),
        max_retries=_parse_int("MAX_RETRIES", default=3, minimum=1),
    )
