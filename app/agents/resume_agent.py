from app.services.ai_service import generate_ai, extract_json_from_text, clean_ai_data, AIServiceError
from app.services.resume_parser import detect_skills, compute_ats_breakdown


def _clean_str_list(val) -> list[str]:
    if not isinstance(val, list):
        return []
    return [str(item).strip() for item in val if str(item).strip()]


class ResumeAgent:
    @staticmethod
    def analyze_resume(extracted_text: str) -> dict:
        """
        Compute deterministic ATS score breakdown and run Gemini AI analysis
        covering skills, education, experience, projects, and improvement tips.
        Raises AIServiceError if Gemini is unavailable or returns invalid output.
        """
        found_skills, missing_skills = detect_skills(extracted_text)
        ats_breakdown = compute_ats_breakdown(extracted_text, found_skills)

        prompt = f"""You are a Senior Technical Recruiter reviewing a student's resume.
Analyze the resume text below and return ONLY valid JSON matching this exact structure:
{{
  "skills": ["Skill 1", "Skill 2"],
  "education": ["Degree, Institution, Year/CGPA if present"],
  "experience": ["Role or Internship summary if present (or empty list if none)"],
  "projects": ["Project title and brief technical summary"],
  "strengths": ["Clear strength 1", "Clear strength 2"],
  "weaknesses": ["Specific gap 1", "Specific gap 2"],
  "missing_skills": ["Recommended missing skill 1", "Recommended missing skill 2"],
  "suggestions": ["Actionable improvement suggestion 1", "Actionable improvement suggestion 2"],
  "job_roles": ["Suitable entry-level role 1", "Suitable entry-level role 2"]
}}

Resume Content:
{extracted_text[:7000]}
"""
        raw_response = generate_ai(prompt)
        data = clean_ai_data(extract_json_from_text(raw_response))

        if not isinstance(data, dict) or not data:
            raise AIServiceError(
                "Gemini AI returned an unexpected response format while analyzing your resume. Please try again.",
                technical_details="Failed to parse JSON from resume analysis response",
                can_retry=True
            )

        ai_skills = _clean_str_list(data.get("skills"))
        merged_skills = list(dict.fromkeys(found_skills + ai_skills))

        ai_missing = _clean_str_list(data.get("missing_skills"))
        merged_missing = list(dict.fromkeys(ai_missing + [s for s in missing_skills if s not in merged_skills]))[:10]

        education = _clean_str_list(data.get("education"))
        experience = _clean_str_list(data.get("experience"))
        projects = _clean_str_list(data.get("projects"))
        strengths = _clean_str_list(data.get("strengths"))
        weaknesses = _clean_str_list(data.get("weaknesses"))
        suggestions = _clean_str_list(data.get("suggestions"))
        job_roles = _clean_str_list(data.get("job_roles"))

        # Add section-aware suggestions if any core ATS sections are missing
        for missing_sec in ats_breakdown["missing_sections"]:
            hint = f"Add a dedicated '{missing_sec}' section to improve ATS parsing."
            if hint not in suggestions:
                suggestions.append(hint)

        return {
            "ats_score": ats_breakdown["total_score"],
            "ats_breakdown": ats_breakdown,
            "skills": merged_skills,
            "missing_skills": merged_missing,
            "education": education,
            "experience": experience,
            "projects": projects,
            "strengths": strengths,
            "weaknesses": weaknesses,
            "suggestions": suggestions,
            "job_roles": job_roles,
        }
