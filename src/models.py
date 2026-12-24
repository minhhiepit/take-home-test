from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

@dataclass(frozen=True)
class RawArticle:
    article_id: str
    title: str
    html_url: str
    body_html: str
    updated_at: str
    section_id: int | None = None
    locale: str = "en-us"

@dataclass(frozen=True)
class CleanedArticle:
    article_id: str
    title: str
    slug: str
    html_url: str
    updated_at: str
    markdown: str
    content_hash: str
    file_path: Path | None = None

@dataclass(frozen=True)
class RemoteDocState:
    document_name: str
    display_name: str
    article_id: str
    content_hash: str
    updated_at: str = ""
    source_url: str = ""
    slug: str = ""

@dataclass
class SyncPlan:

    to_add: list[CleanedArticle] = field(default_factory=list)
    to_update: list[tuple[CleanedArticle, list[RemoteDocState]]] = field(default_factory=list)
    skipped: list[CleanedArticle] = field(default_factory=list)
    duplicates_to_delete: list[RemoteDocState] = field(default_factory=list)

@dataclass(frozen=True)
class SyncResult:
    store_name: str
    added: int
    updated: int
    skipped: int
    total_files: int
    total_chunks: int
    uploaded_chunks: int
