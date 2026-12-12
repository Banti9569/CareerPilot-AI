from app.services.ai_service import generate_ai, extract_json_from_text, clean_ai_data, AIServiceError


class InterviewAgent:
    @staticmethod
    def generate_interview(job_role: str, experience: str, interview_type: str) -> dict:
        prompt = f"""You are a Technical and HR Interview Coach.
Generate 6 realistic interview questions for the role below.
If Interview Type is "Both", include 3 Technical questions and 3 HR questions.
If Interview Type is "Technical", make all 6 questions Technical.
If Interview Type is "HR", make all 6 questions HR.

Return ONLY valid JSON with this exact schema:
{{
  "items": [
    {{
      "category": "Technical",
      "question": "Interview question...",
      "answer": "Clear sample answer...",
      "tip": "Practical preparation tip..."
    }}
  ]
}}

Job Role: {job_role}
Experience Level: {experience}
Interview Type: {interview_type}
"""
        raw = generate_ai(prompt)
        data = clean_ai_data(extract_json_from_text(raw))

        if not isinstance(data, dict):
            raise AIServiceError(
                "Gemini AI returned an unexpected response format while generating interview questions. Please try again.",
                technical_details="Invalid JSON structure from interview generator",
                can_retry=True
            )

        items = data.get("items")
        if isinstance(items, list) and items:
            questions, answers, tips, categories = [], [], [], []
            for item in items:
                if not isinstance(item, dict):
                    continue
                q = str(item.get("question", "")).strip()
                a = str(item.get("answer", "")).strip()
                t = str(item.get("tip", "")).strip()
                c = str(item.get("category", "Technical")).strip()
                if q:
                    questions.append(q)
                    answers.append(a or "Structure your response clearly with examples.")
                    tips.append(t or "Explain your reasoning step by step.")
                    categories.append("HR" if "hr" in c.lower() or "behav" in c.lower() else "Technical")
            if questions:
                return {
                    "questions": questions,
                    "answers": answers,
                    "tips": tips,
                    "categories": categories,
                }

        # Fallback if model returned parallel arrays instead of items list
        questions = [str(q).strip() for q in (data.get("questions") or []) if str(q).strip()]
        if not questions:
            raise AIServiceError(
                "Gemini AI did not return any interview questions. Please try again.",
                technical_details="Empty questions list in Gemini JSON response",
                can_retry=True
            )

        answers = [str(a).strip() for a in (data.get("answers") or [])]
        tips = [str(t).strip() for t in (data.get("tips") or [])]
        categories = [str(c).strip() for c in (data.get("categories") or [])]
        while len(categories) < len(questions):
            categories.append("HR" if interview_type.lower().startswith("hr") else "Technical")

        return {
            "questions": questions,
            "answers": answers,
            "tips": tips,
            "categories": categories,
        }
