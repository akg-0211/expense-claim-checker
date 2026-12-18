import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types, errors

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MODEL = "gemini-2.5-flash"          # 404 aaye to yahi naam badlo
RETRY_CODES = {429, 500, 503, 504}  # temporary errors: dobara try karna theek hai
_client = None


def _get_client():
    global _client
    if _client is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY nahi mili. Project root ki .env file check karo.")
        _client = genai.Client(api_key=key)
    return _client


def call_llm(prompt, max_tries=4):
    """Ek hi jagah jahan LLM bulaya jaata hai. Ollama baad mein sirf yahi function badlega."""
    for attempt in range(max_tries):
        try:
            resp = _get_client().models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"),
            )
            return resp.text or ""
        except errors.APIError as e:
            # galat key (400/403) pe retry bekaar hai; sirf temporary errors pe backoff
            if e.code in RETRY_CODES and attempt < max_tries - 1:
                time.sleep(2 ** attempt)
                continue
            raise