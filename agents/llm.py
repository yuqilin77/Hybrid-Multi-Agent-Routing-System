import os
import time

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

_client = None


def get_client():
    global _client
    if _client is None:
        from google import genai
        _client = genai.Client()
    return _client


def generate(contents, config, retries=3):
    """Call the model, retrying per-minute rate limits and overload errors."""
    for attempt in range(retries):
        try:
            return get_client().models.generate_content(
                model=MODEL_NAME, contents=contents, config=config)
        except Exception as e:
            msg = str(e)
            # The daily quota won't recover within a run, so don't wait on it.
            transient = "503" in msg or ("429" in msg and "PerDay" not in msg)
            if not transient or attempt == retries - 1:
                raise
            time.sleep(6 * (attempt + 1))
