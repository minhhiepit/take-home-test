from __future__ import annotations

import logging
import sys

from src.config import load_settings
from src.pipeline import run_sync_pipeline


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )

    try:
        settings = load_settings(require_api_key=True)
        result = run_sync_pipeline(settings)
    except Exception as exc:
        logging.getLogger(__name__).exception("Sync job failed: %s", exc)
        return 1

    print("\n=== Sync Summary ===")
    print(f"Added:           {result.added}")
    print(f"Updated:         {result.updated}")
    print(f"Skipped:         {result.skipped}")
    print(f"Total Files:     {result.total_files}")
    print(f"Total Chunks:    {result.total_chunks} (estimated white-space chunks)")
    print(f"Uploaded Chunks: {result.uploaded_chunks}")
    print(f"Store:           {result.store_name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
