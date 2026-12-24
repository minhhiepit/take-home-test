from __future__ import annotations

from pathlib import Path

import pytest

from src.config import Settings
from src.models import CleanedArticle, RawArticle, RemoteDocState
from src.pipeline import run_sync_pipeline

class _FakeScraper:
    def __init__(self, articles: list[RawArticle]) -> None:
        self.articles = articles

    def fetch_articles(
        self,
        max_articles: int = 50,
        required_queries: tuple[str, ...] = ("youtube",),
    ) -> list[RawArticle]:
        return self.articles[:max_articles]

class _FakeVectorStore:
    def __init__(self) -> None:
        self.store_name = "fileSearchStores/fake-store"
        self.docs: dict[str, RemoteDocState] = {}
        self.events: list[tuple[str, str]] = []
        self._counter = 0

    def get_or_create_store(self, store_name: str = "", display_name: str = "") -> str:
        return store_name or self.store_name

    def list_documents(self, store_name: str) -> list[RemoteDocState]:
        return list(self.docs.values())

    def upload_article(self, store_name: str, article: CleanedArticle) -> None:
        self._counter += 1
        doc_name = f"{store_name}/documents/doc-{self._counter}"
        self.docs[doc_name] = RemoteDocState(
            document_name=doc_name,
            display_name=f"{article.slug}.md",
            article_id=article.article_id,
            content_hash=article.content_hash,
            updated_at=article.updated_at,
            source_url=article.html_url,
            slug=article.slug,
        )
        self.events.append(("upload", article.article_id))

    def delete_document(self, document_name: str) -> None:
        removed = self.docs.pop(document_name)
        self.events.append(("delete", removed.article_id))


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        api_key="test-key",
        file_search_store_name="",
        file_search_store_display_name="fake-store",
        embedding_model="models/gemini-embedding-001",
        gemini_model="gemini-3.5-flash-lite",
        zendesk_base_url="https://support.optisigns.com",
        zendesk_locale="en-us",
        max_articles=50,
        articles_dir=tmp_path / "articles",
        request_timeout_seconds=10,
        max_retries=1,
    )

def test_pipeline_add_skip_and_safe_update(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    store = _FakeVectorStore()

    a1 = RawArticle("1", "First Doc", "https://ex.com/1", "<p>Body one</p>", "2026-01-01T00:00:00Z")
    a2 = RawArticle("2", "YouTube Guide", "https://ex.com/2", "<p>Paste link</p>", "2026-01-01T00:00:00Z")

    r1 = run_sync_pipeline(settings, scraper=_FakeScraper([a1, a2]), store=store)
    assert (r1.added, r1.updated, r1.skipped) == (2, 0, 0)
    assert r1.total_files == 2
    assert r1.uploaded_chunks == r1.total_chunks

    store.events.clear()
    r2 = run_sync_pipeline(settings, scraper=_FakeScraper([a1, a2]), store=store)
    assert (r2.added, r2.updated, r2.skipped) == (0, 0, 2)
    assert r2.uploaded_chunks == 0
    assert store.events == []

    store.events.clear()
    a2_updated = RawArticle("2", "YouTube Guide", "https://ex.com/2", "<p>Paste Shorts link</p>", "2026-02-01T00:00:00Z")
    r3 = run_sync_pipeline(settings, scraper=_FakeScraper([a1, a2_updated]), store=store)
    assert (r3.added, r3.updated, r3.skipped) == (0, 1, 1)
    assert store.events == [("upload", "2"), ("delete", "2")]

def test_pipeline_aborts_on_empty_scrape(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    store = _FakeVectorStore()

    with pytest.raises(RuntimeError, match="0 articles"):
        run_sync_pipeline(settings, scraper=_FakeScraper([]), store=store)
