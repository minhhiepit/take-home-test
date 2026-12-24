from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.cleaner import save_articles
from src.config import load_settings
from src.scraper import ZendeskScraper

def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
    )

    settings = load_settings(require_api_key=False)
    scraper = ZendeskScraper(
        base_url=settings.zendesk_base_url,
        locale=settings.zendesk_locale,
        timeout_seconds=settings.request_timeout_seconds,
        max_retries=settings.max_retries,
    )

    raw_articles = scraper.fetch_articles(
        max_articles=settings.max_articles,
        required_queries=("youtube",),
    )

    cleaned = save_articles(raw_articles, settings.articles_dir)

    print(f"\nDone! Saved {len(cleaned)} clean Markdown articles to: {settings.articles_dir.resolve()}")
    youtube_hits = [a for a in cleaned if "youtube" in a.title.lower() or "youtube" in a.slug]
    print(f"YouTube-related articles found: {len(youtube_hits)}")
    for art in youtube_hits[:5]:
        print(f"  - {art.slug}.md -> {art.html_url}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
