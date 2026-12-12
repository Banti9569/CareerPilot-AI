from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import get_db


class UserModel:
    @staticmethod
    def get_by_id(user_id: int):
        db = get_db()
        cursor = db.execute("SELECT * FROM user WHERE id = ?", (user_id,))
        return cursor.fetchone()

    @staticmethod
    def get_by_email(email: str):
        db = get_db()
        cursor = db.execute("SELECT * FROM user WHERE LOWER(email) = LOWER(?)", (email.strip(),))
        return cursor.fetchone()

    @staticmethod
    def create(name: str, email: str, password: str, avatar: str = None) -> int:
        db = get_db()
        hashed_password = generate_password_hash(password)
        cursor = db.execute(
            "INSERT INTO user (name, email, password, avatar) VALUES (?, ?, ?, ?)",
            (name.strip(), email.strip().lower(), hashed_password, avatar)
        )
        db.commit()
        return cursor.lastrowid

    @staticmethod
    def verify_and_upgrade_password(user, raw_password: str) -> bool:
        """
        Verify password. If legacy plaintext password matches, transparently upgrade
        it to secure werkzeug scrypt/pbkdf2 hash.
        """
        stored_hash = user["password"]
        db = get_db()

        if stored_hash.startswith("scrypt:") or stored_hash.startswith("pbkdf2:"):
            return check_password_hash(stored_hash, raw_password)

        if stored_hash == raw_password:
            new_hash = generate_password_hash(raw_password)
            db.execute("UPDATE user SET password = ? WHERE id = ?", (new_hash, user["id"]))
            db.commit()
            return True

        return False

    @staticmethod
    def update_password(user_id: int, new_password: str):
        db = get_db()
        hashed = generate_password_hash(new_password)
        db.execute("UPDATE user SET password = ? WHERE id = ?", (hashed, user_id))
        db.commit()

    @staticmethod
    def update_profile(user_id: int, name: str, avatar: str = None,
                       degree: str = None, skills: str = None,
                       target_role: str = None, bio: str = None):
        db = get_db()
        fields = ["name = ?"]
        values = [name.strip()]

        if avatar is not None:
            fields.append("avatar = ?")
            values.append(avatar)
        if degree is not None:
            fields.append("degree = ?")
            values.append(degree.strip())
        if skills is not None:
            fields.append("skills = ?")
            values.append(skills.strip())
        if target_role is not None:
            fields.append("target_role = ?")
            values.append(target_role.strip())
        if bio is not None:
            fields.append("bio = ?")
            values.append(bio.strip())

        values.append(user_id)
        db.execute(f"UPDATE user SET {', '.join(fields)} WHERE id = ?", tuple(values))
        db.commit()

    @staticmethod
    def is_profile_completed(user) -> bool:
        if not user:
            return False
        data = dict(user)
        return bool(
            (data.get("name") or "").strip()
            and (data.get("degree") or "").strip()
            and (data.get("skills") or "").strip()
            and (data.get("target_role") or "").strip()
        )

    @staticmethod
    def delete(user_id: int):
        db = get_db()
        db.execute("DELETE FROM resumes WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM interview_history WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM roadmaps WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM career_chats WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM password_resets WHERE user_id = ?", (user_id,))
        db.execute("DELETE FROM user WHERE id = ?", (user_id,))
        db.commit()
