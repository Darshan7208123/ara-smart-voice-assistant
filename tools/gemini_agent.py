import os
from pathlib import Path
from typing import Tuple, Optional
from dotenv import load_dotenv
from core.logger import ara_logger

# Load .env safely
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)

_client = None

def _get_api_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()

def is_available() -> bool:
    """Return True if google-genai is installed and key is set."""
    key = _get_api_key()
    if not key or key.startswith("your_"):
        return False
    try:
        from google import genai
        return True
    except ImportError:
        return False

def _init_client():
    global _client
    if _client is not None:
        return _client
    key = _get_api_key()
    if not key:
        return None
    try:
        from google import genai
        _client = genai.Client(api_key=key)
        return _client
    except Exception as e:
        ara_logger.warning(f"Failed to initialize google.genai: {e}")
        return None

def test_connection() -> Tuple[bool, str]:
    """Test connectivity to Gemini API."""
    key = _get_api_key()
    if not key or key.startswith("your_"):
        return False, "GEMINI_API_KEY is not configured in .env."
    client = _init_client()
    if not client:
        return False, "Could not initialize Gemini Client."
    for model_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
        try:
            res = client.models.generate_content(
                model=model_name,
                contents="Ping. Respond with 'Pong'."
            )
            text = res.text.strip() if hasattr(res, "text") and res.text else "Connected"
            return True, f"Gemini ({model_name}) verified: {text[:60]}"
        except Exception as e:
            ara_logger.warning(f"Gemini {model_name} failed: {e}")
    return False, "Gemini models currently unavailable."

def gemini_chat(prompt: str) -> Optional[str]:
    """Query Gemini with fallback models. Returns response string or None."""
    client = _init_client()
    if not client:
        return None
    for model_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=prompt
            )
            if hasattr(res, "text") and res.text:
                return res.text.strip()
        except Exception as e:
            ara_logger.warning(f"Gemini generation error with {model_name}: {e}")
    return None

def gemini_vision(prompt: str, image_obj) -> Optional[str]:
    """Query Gemini Multimodal with image and prompt. Returns response string or None."""
    client = _init_client()
    if not client:
        return None
    for model_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
        try:
            res = client.models.generate_content(
                model=model_name,
                contents=[prompt, image_obj]
            )
            if hasattr(res, "text") and res.text:
                return res.text.strip()
        except Exception as e:
            ara_logger.warning(f"Gemini vision error with {model_name}: {e}")
    return None
