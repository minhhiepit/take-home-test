from __future__ import annotations

import logging
import time
from typing import Any

import requests

from src.models import RawArticle

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class ZendeskScraper:

    def __init__(
        self,
        base_url: str = "https://support.optisigns.com",
        locale: str = "en-us",
        timeout_seconds: int = 20,
        max_retries: int = 3,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.locale = locale
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.session.headers.setdefault(
            "User-Agent",
            "HelpDeskKnowledgeSync/1.0 (+https://support.optisigns.com)",
        )
        self.session.headers.setdefault("Accept", "application/json")

    def _get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout_seconds)
                if response.status_code in RETRYABLE_STATUS_CODES:
                    retry_after = response.headers.get("Retry-After")
                    wait_seconds = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** (attempt - 1)
                    logger.warning(
                        "Zendesk API returned HTTP %s for %s (attempt %d/%d); retrying in %.1fs",
                        response.status_code,
                        url,
                        attempt,
                        self.max_retries,
                        wait_seconds,
                    )
                    if attempt < self.max_retries:
                        time.sleep(wait_seconds)
                        continue
                response.raise_for_status()
                return response.json()
            except (requests.RequestException, ValueError) as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    break
                wait_seconds = 2 ** (attempt - 1)
                logger.warning(
                    "Request error for %s (%s) (attempt %d/%d); retrying in %.1fs",
                    url,
                    exc,
                    attempt,
                    self.max_retries,
                    wait_seconds,
                )
                time.sleep(wait_seconds)

        raise RuntimeError(f"Failed to fetch {url} after {self.max_retries} attempts: {last_error}") from last_error

    @staticmethod
    def _to_raw_article(item: dict[str, Any]) -> RawArticle | None:
        if item.get("draft"):
            return None
        body_html = (item.get("body") or "").strip()
        if not body_html:
            return None
        article_id = str(item.get("id") or "").strip()
        title = (item.get("title") or "").strip()
        html_url = (item.get("html_url") or "").strip()
        updated_at = (item.get("updated_at") or "").strip()
        if not article_id or not title or not html_url:
            return None
        return RawArticle(
            article_id=article_id,
            title=title,
            html_url=html_url,
            body_html=body_html,
            updated_at=updated_at,
            section_id=item.get("section_id"),
            locale=item.get("locale") or "en-us",
        )

    def fetch_articles(
        self,
        max_articles: int = 50,
        required_queries: tuple[str, ...] = ("youtube",),
    ) -> list[RawArticle]:
        collected: list[RawArticle] = []
        seen_ids: set[str] = set()

        def add_items(items: list[dict[str, Any]], limit: int) -> None:
            for item in items:
                if len(collected) >= limit:
                    break
                article = self._to_raw_article(item)
                if article and article.article_id not in seen_ids:
                    seen_ids.add(article.article_id)
                    collected.append(article)

        search_url = f"{self.base_url}/api/v2/help_center/articles/search.json"
        for query in required_queries:
            if len(collected) >= max_articles:
                break
            logger.info("Searching Zendesk Help Center for priority query=%r", query)
            try:
                data = self._get_json(
                    search_url,
                    params={"query": query, "locale": self.locale, "per_page": 10},
                )
                add_items(data.get("results", []), max_articles)
            except RuntimeError as exc:
                logger.warning("Priority search for %r failed (%s); continuing with listing.", query, exc)

        next_url: str | None = f"{self.base_url}/api/v2/help_center/{self.locale}/articles.json"
        params: dict[str, Any] | None = {
            "per_page": min(100, max(30, max_articles)),
            "sort_by": "updated_at",
            "sort_order": "desc",
        }

        while next_url and len(collected) < max_articles:
            logger.info("Fetching articles page: %s", next_url)
            data = self._get_json(next_url, params=params)
            params = None
            add_items(data.get("articles", []), max_articles)
            next_url = data.get("next_page")

        logger.info("Fetched %d unique published articles from %s", len(collected), self.base_url)
        return collected
