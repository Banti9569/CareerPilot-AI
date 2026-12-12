import json
from app.extensions import get_db


class ResumeModel:
    @staticmethod
    def save(user_id: int, filename: str, filepath: str, ats_score: int,
             skills_found: list, missing_skills: list, strengths: list,
             weaknesses: list, suggestions: list, job_roles: list,
             extracted_text: str = "", education: list = None,
             experience: list = None, projects: list = None,
             ats_breakdown: dict = None) -> int:
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO resumes (
                user_id, filename, filepath, ats_score,
                skills_found, missing_skills, strengths, weaknesses,
                suggestions, job_roles, education, experience, projects,
                ats_breakdown, extracted_text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                filename,
                filepath,
                int(ats_score),
                json.dumps(skills_found or []),
                json.dumps(missing_skills or []),
                json.dumps(strengths or []),
                json.dumps(weaknesses or []),
                json.dumps(suggestions or []),
                json.dumps(job_roles or []),
                json.dumps(education or []),
                json.dumps(experience or []),
                json.dumps(projects or []),
                json.dumps(ats_breakdown or {}),
                extracted_text or "",
            )
        )
        db.commit()
        return cursor.lastrowid

    @staticmethod
    def get_by_user(user_id: int, limit: int = 10):
        db = get_db()
        cursor = db.execute(
            "SELECT * FROM resumes WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit)
        )
        return [ResumeModel._format_row(r) for r in cursor.fetchall()]

    @staticmethod
    def get_latest(user_id: int):
        db = get_db()
        cursor = db.execute(
            "SELECT * FROM resumes WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
            (user_id,)
        )
        row = cursor.fetchone()
        return ResumeModel._format_row(row) if row else None

    @staticmethod
    def get_by_id(resume_id: int, user_id: int):
        db = get_db()
        cursor = db.execute(
            "SELECT * FROM resumes WHERE id = ? AND user_id = ?",
            (resume_id, user_id)
        )
        row = cursor.fetchone()
        return ResumeModel._format_row(row) if row else None

    @staticmethod
    def _format_row(row):
        if not row:
            return None
        data = dict(row)
        list_keys = [
            "skills_found", "missing_skills", "strengths", "weaknesses",
            "suggestions", "job_roles", "education", "experience", "projects"
        ]
        for key in list_keys:
            val = data.get(key)
            if isinstance(val, str):
                try:
                    parsed = json.loads(val)
                    data[key] = parsed if isinstance(parsed, list) else []
                except Exception:
                    data[key] = []
            elif val is None:
                data[key] = []

        breakdown = data.get("ats_breakdown")
        if isinstance(breakdown, str):
            try:
                parsed = json.loads(breakdown)
                data["ats_breakdown"] = parsed if isinstance(parsed, dict) else {}
            except Exception:
                data["ats_breakdown"] = {}
        elif breakdown is None:
            data["ats_breakdown"] = {}

        return data
