import json
from app.extensions import get_db


def _parse_json_list(val, default=None):
    if default is None:
        default = []
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else default
        except Exception:
            return default
    return default


def _parse_json_dict(val, default=None):
    if default is None:
        default = {}
    if isinstance(val, dict):
        return val
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, dict) else default
        except Exception:
            return default
    return default


class HistoryModel:
    # --- Interview Sessions ---
    @staticmethod
    def save_interview(user_id: int, role_title: str, level: str, interview_type: str,
                       questions: list, answers: list, tips: list,
                       categories: list = None) -> int:
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO interview_history (
                user_id, role_title, level, interview_type,
                questions, answers, tips, categories, practiced_indices
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id, role_title, level, interview_type,
                json.dumps(questions or []),
                json.dumps(answers or []),
                json.dumps(tips or []),
                json.dumps(categories or []),
                json.dumps([])
            )
        )
        db.commit()
        return cursor.lastrowid

    @staticmethod
    def get_interviews(user_id: int, limit: int = 10):
        db = get_db()
        cursor = db.execute(
            "SELECT * FROM interview_history WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit)
        )
        results = []
        for r in cursor.fetchall():
            data = dict(r)
            for k in ["questions", "answers", "tips", "categories", "practiced_indices"]:
                data[k] = _parse_json_list(data.get(k))
            results.append(data)
        return results

    @staticmethod
    def toggle_interview_question(interview_id: int, user_id: int, question_index: int):
        db = get_db()
        cursor = db.execute(
            "SELECT practiced_indices FROM interview_history WHERE id = ? AND user_id = ?",
            (interview_id, user_id)
        )
        row = cursor.fetchone()
        if not row:
            return []
        indices = set(_parse_json_list(row["practiced_indices"]))
        if question_index in indices:
            indices.remove(question_index)
        else:
            indices.add(question_index)

        new_list = sorted(list(indices))
        db.execute(
            "UPDATE interview_history SET practiced_indices = ? WHERE id = ? AND user_id = ?",
            (json.dumps(new_list), interview_id, user_id)
        )
        db.commit()
        return new_list

    # --- Learning Roadmaps ---
    @staticmethod
    def save_roadmap(user_id: int, target_career: str, level: str, hours: int,
                     skills: list, timeline: list, resources: dict, final_advice: str) -> int:
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO roadmaps (
                user_id, target_career, level, hours,
                skills, timeline, completed_steps, resources, final_advice
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id, target_career, level, hours,
                json.dumps(skills or []),
                json.dumps(timeline or []),
                json.dumps([]),
                json.dumps(resources or {}),
                final_advice or ""
            )
        )
        db.commit()
        return cursor.lastrowid

    @staticmethod
    def _format_roadmap(row):
        if not row:
            return None
        data = dict(row)
        data["skills"] = _parse_json_list(data.get("skills"))
        data["timeline"] = _parse_json_list(data.get("timeline"))
        data["completed_steps"] = _parse_json_list(data.get("completed_steps"))
        data["resources"] = _parse_json_dict(data.get("resources"))
        return data

    @staticmethod
    def get_latest_roadmap(user_id: int):
        db = get_db()
        cursor = db.execute(
            "SELECT * FROM roadmaps WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
            (user_id,)
        )
        return HistoryModel._format_roadmap(cursor.fetchone())

    @staticmethod
    def get_roadmaps(user_id: int, limit: int = 10):
        db = get_db()
        cursor = db.execute(
            "SELECT * FROM roadmaps WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit)
        )
        return [HistoryModel._format_roadmap(r) for r in cursor.fetchall()]

    @staticmethod
    def get_roadmap_by_id(roadmap_id: int, user_id: int):
        db = get_db()
        cursor = db.execute(
            "SELECT * FROM roadmaps WHERE id = ? AND user_id = ?",
            (roadmap_id, user_id)
        )
        return HistoryModel._format_roadmap(cursor.fetchone())

    @staticmethod
    def toggle_roadmap_step(roadmap_id: int, user_id: int, step_index: int):
        db = get_db()
        cursor = db.execute(
            "SELECT completed_steps, timeline FROM roadmaps WHERE id = ? AND user_id = ?",
            (roadmap_id, user_id)
        )
        row = cursor.fetchone()
        if not row:
            return 0, []
        completed = set(_parse_json_list(row["completed_steps"]))
        timeline = _parse_json_list(row["timeline"])

        if step_index in completed:
            completed.remove(step_index)
        else:
            completed.add(step_index)

        comp_list = sorted(list(completed))
        db.execute(
            "UPDATE roadmaps SET completed_steps = ? WHERE id = ? AND user_id = ?",
            (json.dumps(comp_list), roadmap_id, user_id)
        )
        db.commit()
        progress = int((len(comp_list) / max(1, len(timeline))) * 100) if timeline else 0
        return progress, comp_list

    # --- Career Advice ---
    @staticmethod
    def save_career_advice(user_id: int, student_name: str, degree: str, skills: str,
                           interests: str, goal: str, career_path: str, job_roles: list,
                           skills_to_learn: list, expected_salary: str, roadmap: list,
                           final_advice: str) -> int:
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO career_chats (
                user_id, session_id, role, message,
                student_name, degree, skills, interests, goal,
                career_path, job_roles, skills_to_learn, expected_salary, roadmap, final_advice
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id, "advisory", "assistant", final_advice or career_path or "Career Guidance",
                student_name, degree, skills, interests, goal,
                career_path, json.dumps(job_roles or []), json.dumps(skills_to_learn or []),
                expected_salary, json.dumps(roadmap or []), final_advice
            )
        )
        db.commit()
        return cursor.lastrowid

    @staticmethod
    def get_career_advice(user_id: int, limit: int = 5):
        db = get_db()
        cursor = db.execute(
            "SELECT * FROM career_chats WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit)
        )
        results = []
        for r in cursor.fetchall():
            data = dict(r)
            for k in ["job_roles", "skills_to_learn", "roadmap"]:
                data[k] = _parse_json_list(data.get(k))
            results.append(data)
        return results

    @staticmethod
    def get_latest_career_advice(user_id: int):
        advices = HistoryModel.get_career_advice(user_id, limit=1)
        return advices[0] if advices else None
