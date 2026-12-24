from __future__ import annotations

import logging

from src.chunking import estimate_articles_chunks
from src.cleaner import save_articles
from src.config import Settings
from src.models import SyncResult
from src.scraper import ZendeskScraper
from src.sync_state import build_sync_plan
from src.vector_store import GeminiFileSearchStore

logger = logging.getLogger(__name__)


def run_sync_pipeline(
    settings: Settings,
    scraper: ZendeskScraper | None = None,
    store: GeminiFileSearchStore | None = None,
) -> SyncResult:
    active_scraper = scraper or ZendeskScraper(
        base_url=settings.zendesk_base_url,
        locale=settings.zendesk_locale,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.max_retries,
    )
    active_store = store or GeminiFileSearchStore(
        api_key=settings.api_key,
        embedding_model=settings.embedding_model,
        max_tokens_per_chunk=settings.max_tokens_per_chunk,
        max_overlap_tokens=settings.max_overlap_tokens,
    )

    raw_articles = active_scraper.fetch_articles(
        max_articles=settings.max_articles,
        required_queries=("youtube",),
    )
    if not raw_articles:
        raise RuntimeError("Scraper returned 0 articles; aborting sync to avoid empty knowledge base.")

    cleaned_articles = save_articles(raw_articles, settings.articles_dir)

    chunk_estimates, total_chunks = estimate_articles_chunks(
        cleaned_articles,
        max_tokens_per_chunk=settings.max_tokens_per_chunk,
        max_overlap_tokens=settings.max_overlap_tokens,
    )
    chunks_by_id = {est.article_id: est.chunk_count for est in chunk_estimates}
    logger.info(
        "Prepared %d Markdown files (~%d chunks total with max=%d, overlap=%d)",
        len(cleaned_articles),
        total_chunks,
        settings.max_tokens_per_chunk,
        settings.max_overlap_tokens,
    )

    store_name = active_store.get_or_create_store(
        store_name=settings.file_search_store_name,
        display_name=settings.file_search_store_display_name,
    )
    remote_docs = active_store.list_documents(store_name)
    plan = build_sync_plan(cleaned_articles, remote_docs)

    uploaded_chunks = 0

    for dup_doc in plan.duplicates_to_delete:
        active_store.delete_document(dup_doc.document_name)

    for article in plan.to_add:
        active_store.upload_article(store_name, article)
        uploaded_chunks += chunks_by_id.get(article.article_id, 0)

    for article, old_docs in plan.to_update:
        active_store.upload_article(store_name, article)
        uploaded_chunks += chunks_by_id.get(article.article_id, 0)
        for old_doc in old_docs:
            active_store.delete_document(old_doc.document_name)

    result = SyncResult(
        store_name=store_name,
        added=len(plan.to_add),
        updated=len(plan.to_update),
        skipped=len(plan.skipped),
        total_files=len(cleaned_articles),
        total_chunks=total_chunks,
        uploaded_chunks=uploaded_chunks,
    )

    logger.info(
        "Sync Summary -> Added: %d | Updated: %d | Skipped: %d | Files: %d | "
        "Total Chunks: %d | Uploaded Chunks: %d | Store: %s",
        result.added,
        result.updated,
        result.skipped,
        result.total_files,
        result.total_chunks,
        result.uploaded_chunks,
        result.store_name,
    )
    return result
