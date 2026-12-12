from app.services.ai_service import generate_ai, extract_json_from_text, clean_ai_data, AIServiceError


class LearningAgent:
    @staticmethod
    def generate_roadmap(career: str, level: str, hours: int) -> dict:
        prompt = f"""You are an Engineering Curriculum Designer.
Generate a structured learning roadmap divided into 5 clear stages for a student.
Each stage must include topics to study, skills to gain, and one practical project.

Return ONLY valid JSON matching this exact schema:
{{
  "target_career": "{career}",
  "skills": ["Core Skill 1", "Core Skill 2", "Core Skill 3", "Core Skill 4"],
  "stages": [
    {{
      "stage": "Stage 1: Foundations",
      "topics": ["Topic 1", "Topic 2", "Topic 3"],
      "skills": ["Skill A", "Skill B"],
      "project": "Practical hands-on project for Stage 1"
    }}
  ],
  "youtube": ["Recommended channel or course 1", "Recommended channel or course 2"],
  "websites": ["Documentation or learning website 1", "Website 2"],
  "practice": ["Practice platform 1", "Practice platform 2"],
  "final_advice": "2-3 sentences of practical study advice."
}}

Target Role: {career}
Current Level: {level}
Daily Study Time: {hours} hours/day
"""
        raw = generate_ai(prompt)
        data = clean_ai_data(extract_json_from_text(raw))

        if not isinstance(data, dict):
            raise AIServiceError(
                "Gemini AI returned an unexpected format while creating your learning roadmap. Please try again.",
                technical_details="Invalid JSON structure from learning generator",
                can_retry=True
            )

        raw_stages = data.get("stages") or data.get("roadmap") or []
        stages = []
        for idx, st in enumerate(raw_stages, start=1):
            if isinstance(st, dict):
                title = str(st.get("stage") or st.get("title") or f"Stage {idx}").strip()
                topics = [str(t).strip() for t in (st.get("topics") or []) if str(t).strip()]
                skills = [str(s).strip() for s in (st.get("skills") or []) if str(s).strip()]
                project = str(st.get("project") or "").strip()
                stages.append({
                    "stage": title,
                    "topics": topics,
                    "skills": skills,
                    "project": project,
                })
            elif isinstance(st, str) and st.strip():
                stages.append({
                    "stage": st.strip(),
                    "topics": [],
                    "skills": [],
                    "project": "",
                })

        if not stages:
            raise AIServiceError(
                "Gemini AI did not return roadmap stages. Please try again.",
                technical_details="Empty stages list in Gemini JSON response",
                can_retry=True
            )

        return {
            "target_career": str(data.get("target_career") or career).strip(),
            "skills": [str(s).strip() for s in (data.get("skills") or []) if str(s).strip()],
            "stages": stages,
            "youtube": [str(y).strip() for y in (data.get("youtube") or []) if str(y).strip()],
            "websites": [str(w).strip() for w in (data.get("websites") or []) if str(w).strip()],
            "practice": [str(p).strip() for p in (data.get("practice") or []) if str(p).strip()],
            "final_advice": str(data.get("final_advice") or "").strip(),
        }
