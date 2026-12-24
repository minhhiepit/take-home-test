from __future__ import annotations

import logging
import time
from typing import Any

from google import genai

from src.chunking import build_chunking_config
from src.models import CleanedArticle, RemoteDocState

logger = logging.getLogger(__name__)

def _extract_metadata_map(doc: Any) -> dict[str, str]:
    metadata: dict[str, str] = {}
    items = getattr(doc, "custom_metadata", None) or []
    for item in items:
        key = getattr(item, "key", None)
        if not key:
            continue
        string_val = getattr(item, "string_value", None)
        numeric_val = getattr(item, "numeric_value", None)
        if string_val is not None:
            metadata[str(key)] = str(string_val)
        elif numeric_val is not None:
            metadata[str(key)] = str(numeric_val)
    return metadata


class GeminiFileSearchStore:

    def __init__(
        self,
        api_key: str,
        embedding_model: str = "models/gemini-embedding-001",
        max_tokens_per_chunk: int = 300,
        max_overlap_tokens: int = 50,
        poll_interval_seconds: float = 2.0,
        operation_timeout_seconds: float = 180.0,
        upload_delay_seconds: float = 0.5,
        client: Any | None = None,
    ) -> None:
        self.embedding_model = embedding_model
        self.chunking_config = build_chunking_config(max_tokens_per_chunk, max_overlap_tokens)
        self.poll_interval_seconds = poll_interval_seconds
        self.operation_timeout_seconds = operation_timeout_seconds
        self.upload_delay_seconds = upload_delay_seconds
        self.client = client or genai.Client(api_key=api_key)

    def get_or_create_store(self, store_name: str = "", display_name: str = "kb-helpdesk-store") -> str:
        if store_name:
            logger.info("Using configured Gemini File Search Store: %s", store_name)
            store = self.client.file_search_stores.get(name=store_name)
            return store.name

        for store in self.client.file_search_stores.list():
            if getattr(store, "display_name", None) == display_name:
                logger.info("Found existing Gemini File Search Store %r -> %s", display_name, store.name)
                return store.name

        logger.info(
            "Creating new Gemini File Search Store display_name=%r embedding_model=%r",
            display_name,
            self.embedding_model,
        )
        created = self.client.file_search_stores.create(
            config={
                "display_name": display_name,
                "embedding_model": self.embedding_model,
            }
        )
        logger.info("Created Gemini File Search Store: %s", created.name)
        return created.name

    def list_documents(self, store_name: str) -> list[RemoteDocState]:
        remote_docs: list[RemoteDocState] = []
        for doc in self.client.file_search_stores.documents.list(parent=store_name):
            meta = _extract_metadata_map(doc)
            remote_docs.append(
                RemoteDocState(
                    document_name=doc.name,
                    display_name=getattr(doc, "display_name", "") or "",
                    article_id=meta.get("article_id", ""),
                    content_hash=meta.get("content_hash", ""),
                    updated_at=meta.get("updated_at", ""),
                    source_url=meta.get("source_url", ""),
                    slug=meta.get("slug", ""),
                )
            )
        logger.info("Found %d existing documents in %s", len(remote_docs), store_name)
        return remote_docs

    def _wait_for_operation(self, operation: Any, label: str) -> Any:
        started = time.monotonic()
        while not getattr(operation, "done", False):
            elapsed = time.monotonic() - started
            if elapsed > self.operation_timeout_seconds:
                raise TimeoutError(
                    f"Timed out waiting for Gemini indexing of {label} after {self.operation_timeout_seconds:.0f}s."
                )
            time.sleep(self.poll_interval_seconds)
            operation = self.client.operations.get(operation)

        error = getattr(operation, "error", None)
        if error:
            raise RuntimeError(f"Gemini indexing failed for {label}: {error}")
        return operation

    def upload_article(self, store_name: str, article: CleanedArticle) -> None:
        if article.file_path is None:
            raise ValueError(f"Article {article.article_id} has no file_path to upload.")

        custom_metadata = [
            {"key": "article_id", "string_value": article.article_id},
            {"key": "content_hash", "string_value": article.content_hash},
            {"key": "updated_at", "string_value": article.updated_at},
            {"key": "source_url", "string_value": article.html_url},
            {"key": "slug", "string_value": article.slug},
        ]

        logger.info("Uploading %s (article_id=%s) -> %s", article.file_path.name, article.article_id, store_name)
        operation = self.client.file_search_stores.upload_to_file_search_store(
            file_search_store_name=store_name,
            file=str(article.file_path),
            config={
                "display_name": f"{article.slug}.md",
                "mime_type": "text/markdown",
                "chunking_config": self.chunking_config,
                "custom_metadata": custom_metadata,
            },
        )
        self._wait_for_operation(operation, label=article.file_path.name)

        if self.upload_delay_seconds > 0:
            time.sleep(self.upload_delay_seconds)

    def delete_document(self, document_name: str) -> None:
        logger.info("Deleting outdated/duplicate document: %s", document_name)
        self.client.file_search_stores.documents.delete(
            name=document_name,
            config={"force": True},
        )
