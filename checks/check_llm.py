import os

from src.llm import call_llm, MODEL      # import se .env load hoti hai

key = os.getenv("GEMINI_API_KEY")
print("key loaded:", bool(key), "| length:", len(key) if key else 0)
print("model:", MODEL)
print("reply:", call_llm('Reply with exactly this JSON: {"ok": true}'))