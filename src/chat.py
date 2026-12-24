from __future__ import annotations

from google import genai
from google.genai import types

from src.config import DEFAULT_SYSTEM_PROMPT, Settings

class OptiBotChat:

    def __init__(self, settings: Settings) -> None:
        if not settings.file_search_store_name:
            raise ValueError("FILE_SEARCH_STORE_NAME is required to chat. Run main.py first and set it in .env.")
        self.settings = settings
        self.client = genai.Client(api_key=settings.api_key)

    def ask(self, question: str) -> str:
        response = self.client.models.generate_content(
            model=self.settings.gemini_model,
            contents=question,
            config=types.GenerateContentConfig(
                system_instruction=DEFAULT_SYSTEM_PROMPT,
                tools=[
                    types.Tool(
                        file_search=types.FileSearch(
                            file_search_store_names=[self.settings.file_search_store_name],
                        )
                    )
                ],
            ),
        )
        return (response.text or "").strip() or "Sorry, I could not find an answer in the docs."
