from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from google import genai
from google.genai import types

from src.config import DEFAULT_SYSTEM_PROMPT, load_settings
from src.vector_store import GeminiFileSearchStore

DEFAULT_QUESTION = "How do I add a YouTube video?"


def main() -> int:
    settings = load_settings(require_api_key=True)
    question = " ".join(sys.argv[1:]).strip() or DEFAULT_QUESTION

    store_helper = GeminiFileSearchStore(api_key=settings.api_key)
    store_name = store_helper.get_or_create_store(
        store_name=settings.file_search_store_name,
        display_name=settings.file_search_store_display_name,
    )

    client = genai.Client(api_key=settings.api_key)
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=DEFAULT_SYSTEM_PROMPT,
            tools=[
                types.Tool(
                    file_search=types.FileSearch(
                        file_search_store_names=[store_name],
                    )
                )
            ],
        ),
    )

    print(f"Question: {question}")
    print(f"Store:    {store_name}")
    print("\n--- OptiBot Reply ---")
    print(response.text)

    candidates = getattr(response, "candidates", None) or []
    if candidates and getattr(candidates[0], "grounding_metadata", None):
        gm = candidates[0].grounding_metadata
        chunks = getattr(gm, "grounding_chunks", None) or []
        print(f"\n--- Grounding Chunks Retrieved: {len(chunks)} ---")
        seen_titles: set[str] = set()
        for chunk in chunks:
            ctx = getattr(chunk, "retrieved_context", None)
            title = getattr(ctx, "title", None) if ctx else None
            if title and title not in seen_titles:
                seen_titles.add(title)
                print(f"  - {title}")

    return 0

if __name__ == "__main__":
    raise SystemExit(main())
