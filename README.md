## Setup

```bash
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# macOS / Linux:        source .venv/bin/activate
pip install -r requirements.txt
cp .env.sample .env
```

Set `API_KEY` (Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)) in `.env`. After the first sync, optionally pin `FILE_SEARCH_STORE_NAME` in `.env` so subsequent runs reuse the same store.

## Run Locally & Docker

```bash
# 1. Full incremental sync (scrape -> clean -> diff -> upload delta -> exit 0)
python main.py

# 2. Sanity-check the assistant with the required verbatim system prompt
python scripts/query_test.py "How do I add a YouTube video?"

# 3. Run offline unit tests (12 tests)
pytest

# 4. Optional: launch the local chat web UI at http://127.0.0.1:8000
python web/server.py

# 5. Docker (runs once and exits with code 0)
docker build -t kb-sync .
docker run --rm -e API_KEY=your_gemini_api_key kb-sync main.py
```

## Architecture & Chunking Strategy

- **Scrape & Clean (`src/scraper.py`, `src/cleaner.py`):** Pulls **50** published articles via Zendesk API (pagination, exponential-backoff retries, drafts excluded, priority topic coverage). Strips scripts/nav/ads/widgets while preserving headings, fenced code blocks, tables, and relative links, prepending an `Article URL:` header for exact citations.
- **Chunking (`src/chunking.py`):** Configured with Gemini `white_space_config` (`max_tokens_per_chunk=300`, `max_overlap_tokens=50`, ~17% overlap). Help Center guides consist of short step-by-step sections; 300-word chunks keep each procedure and code block intact while 50-word overlap preserves context across boundaries. A matching local sliding-window estimator (stride `250`) logs embedded chunk counts (**50 files / ~121 chunks**).
- **Stateless Delta Detection (`src/sync_state.py`, `src/vector_store.py`):** Each uploaded document stores `article_id`, `content_hash` (SHA-256 of title + URL + cleaned body), `updated_at`, `source_url`, and `slug` in `custom_metadata`. Each run lists remote metadata and uploads only new or modified articles (uploading replacements before deleting stale docs), requiring no local disk state.

## Daily Job & Logs

- **Platform & Schedule:** Render Cron Job (`render.yaml`, Docker runtime) — runs once daily at `02:00 UTC` (`0 2 * * *`)
- **Latest Run Logs:** [Render Cron Job Logs](https://dashboard.render.com) *(replace with your Render cron URL; screenshot artifact below)*

![Render Cron Job run logs](assets/render_cron_logs.png)

## Assistant Sanity Check

Sample query: *"How do I add a YouTube video?"* (returns concise steps with cited article URLs):

![Assistant answering sample question with citations](assets/assistant_sanity_check.png)

Optional Web Chat UI (`python web/server.py`):

![Web Chat UI demo](assets/web_chat_demo.png)
