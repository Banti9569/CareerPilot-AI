import sqlite3
import os
import hmac
import hashlib
import secrets
import time
from flask import g, current_app, session, request, abort

def get_db():
    """Retrieve or create SQLite connection tied to the current application context."""
    db = getattr(g, "_database", None)
    if db is None:
        db_path = current_app.config.get("DB_PATH")
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        db = g._database = sqlite3.connect(db_path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
    return db

def close_db(exception=None):
    """Close the database connection at the end of the request."""
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

# In-memory sliding window rate limiter for auth routes
_failed_attempts = {}

def check_rate_limit(key: str, max_attempts: int = 5, window_seconds: int = 300) -> bool:
    """Return True if under rate limit, False if rate limited."""
    now = time.time()
    attempts = _failed_attempts.get(key, [])
    # Filter attempts within window
    attempts = [t for t in attempts if now - t < window_seconds]
    _failed_attempts[key] = attempts
    return len(attempts) < max_attempts

def record_failed_attempt(key: str):
    now = time.time()
    if key not in _failed_attempts:
        _failed_attempts[key] = []
    _failed_attempts[key].append(now)

def clear_failed_attempts(key: str):
    _failed_attempts.pop(key, None)

# Lightweight CSRF Protection
def generate_csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(32)
    return session["_csrf_token"]

def validate_csrf():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        # Allow disabling in test environment
        if current_app.config.get("TESTING"):
            return
        token = (
            request.form.get("csrf_token")
            or request.headers.get("X-CSRFToken")
            or request.headers.get("X-CSRF-Token")
            or (request.is_json and request.get_json(silent=True) and request.get_json(silent=True).get("csrf_token"))
        )
        expected = session.get("_csrf_token")
        if not expected or not token or not hmac.compare_digest(expected, token):
            abort(400, description="Invalid or missing CSRF token. Please refresh the page and try again.")
