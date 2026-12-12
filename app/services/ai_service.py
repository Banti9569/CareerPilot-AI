import os
import time
import json
import re
import hashlib
import sqlite3
import logging
from pathlib import Path
from flask import current_app
from google import genai
from google.genai import types

logger = logging.getLogger("gemini_service")
logger.setLevel(logging.INFO)


class AIServiceError(Exception):
    """Custom user-friendly exception for AI operations."""

    def __init__(self, message: str, technical_details: str = "", can_retry: bool = True):
        super().__init__(message)
        self.message = message
        self.technical_details = technical_details
        self.can_retry = can_retry


def _redact_key(text: str) -> str:
    """Ensure GEMINI_API_KEY is never exposed in log messages."""
    msg = str(text or "")
    try:
        key = (current_app.config.get("GEMINI_API_KEY") if current_app else None) or os.getenv("GEMINI_API_KEY") or ""
        if key and len(key) > 6 and key in msg:
            msg = msg.replace(key, "[REDACTED]")
    except Exception:
        pass
    return msg


def log_gemini_error(model: str, exc: Exception):
    """Print Gemini failure details to stdout for Render Logs and append to log file."""
    safe_msg = _redact_key(str(exc))
    err_type = type(exc).__name__
    print("GEMINI_ERROR:", model, err_type, safe_msg, flush=True)
    _log_error(f"Model [{model}] {err_type} - {safe_msg}")


def _get_client():
    api_key = current_app.config.get("GEMINI_API_KEY") if current_app else os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your_gemini_api_key_here":
        err = AIServiceError(
            "Gemini API key is not configured. Please add a valid GEMINI_API_KEY to your .env file.",
            technical_details="Missing GEMINI_API_KEY",
            can_retry=False
        )
        log_gemini_error("client_setup", err)
        raise err
    try:
        return genai.Client(api_key=api_key)
    except Exception as e:
        log_gemini_error("client_setup", e)
        raise AIServiceError(
            "Could not initialize Gemini AI client. Please verify GEMINI_API_KEY.",
            technical_details=_redact_key(str(e)),
            can_retry=False
        )


def _log_error(msg: str):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {_redact_key(msg)}"
    try:
        log_dir = Path(current_app.config.get("LOG_DIR", "logs")) if current_app else Path("logs")
        log_dir.mkdir(exist_ok=True)
        log_file = log_dir / "gemini_errors.log"
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as log_exc:
        print("GEMINI_ERROR:", "file_log", type(log_exc).__name__, _redact_key(str(log_exc)), flush=True)


def _get_cache(prompt_hash: str, db_path: str):
    if not db_path or not os.path.exists(db_path):
        return None
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT response_text FROM ai_cache WHERE prompt_hash = ?", (prompt_hash,))
            row = cursor.fetchone()
            if row:
                return row[0]
    except Exception as e:
        log_gemini_error("cache_read", e)
    return None


def _set_cache(prompt_hash: str, response_text: str, db_path: str):
    if not db_path:
        return
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO ai_cache (prompt_hash, response_text) VALUES (?, ?)",
                (prompt_hash, response_text)
            )
            conn.commit()
    except Exception as e:
        log_gemini_error("cache_write", e)


def clean_ai_text(value: str) -> str:
    """Strip unsafe HTML/script tags and control characters from AI text output."""
    if not isinstance(value, str):
        value = str(value or "")
    # Remove <script>...</script> and <style>...</style> blocks completely
    cleaned = re.sub(r"(?is)<(script|style).*?>.*?</\1>", "", value)
    # Strip any remaining HTML tags
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    # Strip non-printable control chars (preserve \n and \t)
    cleaned = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", cleaned)
    return cleaned.strip()


def clean_ai_data(obj):
    """Recursively sanitize AI-generated strings, lists, and dicts."""
    if isinstance(obj, str):
        return clean_ai_text(obj)
    if isinstance(obj, list):
        return [clean_ai_data(item) for item in obj]
    if isinstance(obj, dict):
        return {clean_ai_text(str(k)): clean_ai_data(v) for k, v in obj.items()}
    return obj


def extract_json_from_text(text: str):
    """Extract valid JSON even if surrounded by markdown code blocks or preamble text."""
    if not text:
        return {}
    clean = text.strip()

    try:
        return json.loads(clean)
    except Exception:
        pass

    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", clean)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except Exception:
            pass

    first_brace = clean.find("{")
    last_brace = clean.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        try:
            return json.loads(clean[first_brace:last_brace + 1])
        except Exception:
            pass

    first_bracket = clean.find("[")
    last_bracket = clean.rfind("]")
    if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
        try:
            return json.loads(clean[first_bracket:last_bracket + 1])
        except Exception:
            pass

    return {}


def generate_ai(prompt: str, system_instruction: str = None) -> str:
    """
    Reusable Gemini API service function.
    - Checks SQLite cache first to avoid unnecessary API calls
    - Uses current google-genai `client.models.generate_content` with model fallback chain
    - Handles 404, 429 quota, 503 busy, and auth errors cleanly
    - Raises AIServiceError with user-friendly messages instead of crashing or faking outputs
    """
    if not prompt or not prompt.strip():
        raise AIServiceError("Prompt cannot be empty.", can_retry=False)

    db_path = current_app.config.get("DB_PATH") if current_app else "instance/database.db"
    cache_enabled = current_app.config.get("AI_CACHE_ENABLED", True) if current_app else True

    cache_key = hashlib.sha256((prompt + (system_instruction or "")).encode("utf-8")).hexdigest()
    if cache_enabled:
        cached_result = _get_cache(cache_key, db_path)
        if cached_result:
            return cached_result

    models = current_app.config.get("GEMINI_MODELS", [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite"
    ]) if current_app else ["gemini-3.8-flash", "gemini-3.5-flash-lite"]

    client = _get_client()
    last_error = None

    config = None
    if system_instruction:
        config = types.GenerateContentConfig(system_instruction=system_instruction)

    for model in models:
        for attempt in range(1, 3):
            try:
                kwargs = {"model": model, "contents": prompt}
                if config is not None:
                    kwargs["config"] = config

                res = client.models.generate_content(**kwargs)
                output_text = getattr(res, "text", "")

                if output_text and output_text.strip():
                    result = output_text.strip()
                    if cache_enabled:
                        _set_cache(cache_key, result, db_path)
                    return result
                raise ValueError("Gemini returned an empty response.")

            except Exception as e:
                err_text = _redact_key(str(e))
                last_error = e
                log_gemini_error(model, e)

                # Invalid API key: fail immediately without retrying other models
                if "API_KEY_INVALID" in err_text or "401" in err_text or "403" in err_text:
                    raise AIServiceError(
                        "Your Gemini API key appears invalid or lacks permission. Please verify GEMINI_API_KEY in .env.",
                        technical_details=err_text,
                        can_retry=False
                    )

                # Model retired/not found: try next model immediately
                if "404" in err_text or "NOT_FOUND" in err_text:
                    break

                if attempt < 2:
                    time.sleep(0.8 * attempt)

    raw_error_str = _redact_key(str(last_error)) if last_error else "Unknown error"
    if "429" in raw_error_str or "RESOURCE_EXHAUSTED" in raw_error_str or "quota" in raw_error_str.lower():
        friendly_msg = "Gemini API rate limit or quota reached. Please wait a moment and try again."
    elif "503" in raw_error_str or "UNAVAILABLE" in raw_error_str:
        friendly_msg = "Gemini AI servers are temporarily busy. Please try again shortly."
    elif "404" in raw_error_str or "NOT_FOUND" in raw_error_str:
        friendly_msg = "No configured Gemini model is currently available. Please check GEMINI_MODELS in configuration."
    else:
        friendly_msg = "Unable to connect to Gemini AI right now. Please check your internet connection and API key, then try again."

    raise AIServiceError(friendly_msg, technical_details=raw_error_str, can_retry=True)
