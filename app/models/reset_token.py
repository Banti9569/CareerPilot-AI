import secrets
import time
from app.extensions import get_db

class ResetTokenModel:
    EXPIRATION_SECONDS = 30 * 60  # 30 minutes

    @staticmethod
    def create_token(user_id: int) -> str:
        db = get_db()
        token = secrets.token_urlsafe(32)
        expires_at = int(time.time()) + ResetTokenModel.EXPIRATION_SECONDS
        
        # Invalidate old unused tokens for this user
        db.execute("UPDATE password_resets SET used = 1 WHERE user_id = ?", (user_id,))
        
        db.execute(
            "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (?, ?, ?, 0)",
            (user_id, token, expires_at)
        )
        db.commit()
        return token

    @staticmethod
    def validate_token(token: str):
        """Returns user_id if token is valid and unexpired, None otherwise."""
        db = get_db()
        now = int(time.time())
        cursor = db.execute(
            "SELECT user_id, expires_at, used FROM password_resets WHERE token = ?",
            (token.strip(),)
        )
        row = cursor.fetchone()
        if not row:
            return None
        if row["used"] == 1:
            return None
        if row["expires_at"] < now:
            return None
        return row["user_id"]

    @staticmethod
    def mark_used(token: str):
        db = get_db()
        db.execute("UPDATE password_resets SET used = 1 WHERE token = ?", (token.strip(),))
        db.commit()
