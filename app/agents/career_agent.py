from app.services.ai_service import generate_ai, extract_json_from_text, clean_ai_data, AIServiceError


class CareerAgent:
    @staticmethod
    def get_advice(name: str, degree: str, skills: str, interests: str, goal: str) -> dict:
        prompt = f"""You are a Career Advisor helping a college student plan their career.
Analyze the student's profile and return ONLY valid JSON matching this exact structure:
{{
  "career_path": "Recommended career path title",
  "job_roles": ["Target role 1", "Target role 2", "Target role 3"],
  "skills_to_learn": ["Skill 1", "Skill 2", "Skill 3", "Skill 4"],
  "expected_salary": "Realistic entry-level salary range",
  "roadmap": [
    "Step 1: ...",
    "Step 2: ...",
    "Step 3: ...",
    "Step 4: ..."
  ],
  "final_advice": "2-3 sentences of practical, personalized career advice."
}}

Student Profile:
- Name: {name}
- Education / Degree: {degree}
- Current Skills: {skills}
- Interests: {interests}
- Career Goal: {goal}
"""
        response_text = generate_ai(prompt)
        data = clean_ai_data(extract_json_from_text(response_text))

        if not isinstance(data, dict) or not data.get("career_path"):
            raise AIServiceError(
                "Gemini AI returned an incomplete career guidance response. Please try again.",
                technical_details="Missing career_path in Gemini JSON response",
                can_retry=True
            )

        return {
            "career_path": str(data.get("career_path", "")).strip(),
            "job_roles": [str(r).strip() for r in (data.get("job_roles") or []) if str(r).strip()],
            "skills_to_learn": [str(s).strip() for s in (data.get("skills_to_learn") or []) if str(s).strip()],
            "expected_salary": str(data.get("expected_salary", "")).strip(),
            "roadmap": [str(step).strip() for step in (data.get("roadmap") or []) if str(step).strip()],
            "final_advice": str(data.get("final_advice", "")).strip(),
        }
