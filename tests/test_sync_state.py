from __future__ import annotations

from src.models import CleanedArticle, RemoteDocState
from src.sync_state import build_sync_plan

def _article(article_id: str, content_hash: str) -> CleanedArticle:
    return CleanedArticle(
        article_id=article_id,
        title=f"Title {article_id}",
        slug=f"title-{article_id}",
        html_url=f"https://support.optisigns.com/hc/en-us/articles/{article_id}",
        updated_at="2026-12-01T00:00:00Z",
        markdown=f"Body {article_id}",
        content_hash=content_hash,
    )

def _remote(doc_id: str, article_id: str, content_hash: str) -> RemoteDocState:
    return RemoteDocState(
        document_name=f"fileSearchStores/s1/documents/{doc_id}",
        display_name=f"title-{article_id}.md",
        article_id=article_id,
        content_hash=content_hash,
    )

def test_build_sync_plan_added_updated_skipped() -> None:
    local = [
        _article("1", "hash-new"),
        _article("2", "hash-same"),
        _article("3", "hash-v2"),
    ]
    remote = [
        _remote("doc-2", "2", "hash-same"),
        _remote("doc-3", "3", "hash-v1"),
    ]

    plan = build_sync_plan(local, remote)

    assert [a.article_id for a in plan.to_add] == ["1"]
    assert [a.article_id for a in plan.skipped] == ["2"]
    assert [(a.article_id, [d.document_name for d in olds]) for a, olds in plan.to_update] == [
        ("3", ["fileSearchStores/s1/documents/doc-3"])
    ]
    assert plan.duplicates_to_delete == []

def test_build_sync_plan_cleans_duplicate_remote_docs_on_skip() -> None:
    local = [_article("2", "hash-latest")]
    remote = [
        _remote("doc-old", "2", "hash-old"),
        _remote("doc-keep", "2", "hash-latest"),
        _remote("doc-dup", "2", "hash-latest"),
    ]

    plan = build_sync_plan(local, remote)

    assert [a.article_id for a in plan.skipped] == ["2"]
    assert plan.to_add == []
    assert plan.to_update == []
    deleted_names = {d.document_name for d in plan.duplicates_to_delete}
    assert deleted_names == {
        "fileSearchStores/s1/documents/doc-old",
        "fileSearchStores/s1/documents/doc-dup",
    }
