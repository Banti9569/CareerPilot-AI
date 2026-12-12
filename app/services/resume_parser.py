import os
import re
from PyPDF2 import PdfReader

SKILL_CATALOGUE = [
    "Python", "Java", "C", "C++", "C#", "Go", "Rust", "SQL", "MySQL", "PostgreSQL",
    "MongoDB", "SQLite", "Flask", "Django", "FastAPI", "HTML", "HTML5", "CSS", "CSS3",
    "JavaScript", "TypeScript", "React", "Next.js", "Vue.js", "Node.js", "Express",
    "Git", "GitHub", "Linux", "Docker", "Kubernetes", "AWS", "Azure", "GCP",
    "Machine Learning", "Deep Learning", "Artificial Intelligence", "TensorFlow",
    "PyTorch", "Scikit-learn", "Data Science", "Pandas", "NumPy", "OpenCV",
    "REST API", "GraphQL", "Data Structures", "Algorithms", "OOP", "DBMS",
    "Operating Systems", "Computer Networks", "Agile", "Scrum", "CI/CD",
    "Unit Testing", "Pytest", "Tailwind CSS", "Bootstrap", "Power BI", "Excel"
]

ACTION_VERBS = [
    "built", "developed", "designed", "implemented", "created", "engineered",
    "optimized", "improved", "reduced", "increased", "automated", "deployed",
    "integrated", "analyzed", "led", "managed", "collaborated", "tested", "resolved"
]


def extract_text_from_pdf(filepath: str) -> str:
    """Extract clean text from a PDF file using PyPDF2."""
    if not os.path.exists(filepath):
        return ""
    extracted_pages = []
    try:
        with open(filepath, "rb") as f:
            reader = PdfReader(f)
            if getattr(reader, "is_encrypted", False):
                try:
                    reader.decrypt("")
                except Exception:
                    return ""
            for page in reader.pages:
                text = page.extract_text()
                if text and text.strip():
                    extracted_pages.append(text.strip())
    except Exception:
        return ""
    return "\n".join(extracted_pages).strip()


def detect_skills(text: str) -> tuple[list[str], list[str]]:
    """Detect technical skills present in resume text and return missing common skills."""
    if not text:
        return [], SKILL_CATALOGUE[:10]

    text_lower = text.lower()
    found = []
    for skill in SKILL_CATALOGUE:
        if skill in ("C", "C++", "C#"):
            # Handle punctuation-heavy short language names carefully
            escaped = re.escape(skill.lower())
            pattern = r"(?<![a-z0-9])" + escaped + r"(?![a-z0-9+#])"
        else:
            pattern = r"\b" + re.escape(skill.lower()) + r"\b"
        if re.search(pattern, text_lower):
            found.append(skill)

    missing = [s for s in SKILL_CATALOGUE if s not in found][:10]
    return found, missing


def compute_ats_breakdown(text: str, found_skills: list[str]) -> dict:
    """
    Calculate a deterministic, explainable ATS compatibility score (0-100)
    from actual resume text and detected skills. Never uses random numbers.
    """
    text_lower = (text or "").lower()
    words = re.findall(r"\b\w+\b", text or "")
    word_count = len(words)

    # 1. Important Resume Sections (40 points max, 8 points per section)
    has_email = bool(re.search(r"[\w\.\+\-]+@[\w\-]+\.[\w\.\-]+", text or ""))
    has_phone = bool(re.search(r"(\+?\d[\d\-\s]{7,14}\d)", text or ""))
    sections = {
        "Contact Info": has_email or has_phone,
        "Education": any(k in text_lower for k in [
            "education", "b.tech", "b.e", "bachelor", "master", "university",
            "college", "institute", "cgpa", "gpa", "degree"
        ]),
        "Skills": any(k in text_lower for k in [
            "skills", "technical skills", "technologies", "programming languages", "tech stack"
        ]) or len(found_skills) >= 3,
        "Experience": any(k in text_lower for k in [
            "experience", "internship", "intern", "work history", "employment", "trainee"
        ]),
        "Projects": any(k in text_lower for k in [
            "projects", "project", "capstone", "github.com"
        ]),
    }

    present_sections = [name for name, ok in sections.items() if ok]
    missing_sections = [name for name, ok in sections.items() if not ok]
    section_score = len(present_sections) * 8  # max 40

    # 2. Technical Keyword Density (30 points max)
    skill_count = len(found_skills)
    keyword_score = min(30, skill_count * 3)

    # 3. Impact Metrics & Action Verbs (15 points max)
    quantified_matches = re.findall(
        r"\b\d+(?:\.\d+)?\s*(?:%|\+|x|ms|s|sec|users|requests|projects|months|years)\b",
        text_lower
    )
    verb_hits = [v for v in ACTION_VERBS if re.search(r"\b" + v + r"\b", text_lower)]
    metrics_pts = min(8, len(quantified_matches) * 3)
    verbs_pts = min(7, len(verb_hits) * 2)
    impact_score = metrics_pts + verbs_pts

    # 4. Length & Readability (15 points max)
    if 220 <= word_count <= 900:
        length_score = 15
        length_note = f"Optimal length ({word_count} words) for a concise student resume."
    elif 120 <= word_count < 220 or 900 < word_count <= 1300:
        length_score = 10
        length_note = f"Acceptable length ({word_count} words); ideal target is 250-800 words."
    else:
        length_score = 5 if word_count >= 40 else 2
        length_note = f"Resume has {word_count} words; aim for 250-800 words of focused content."

    total_score = min(100, max(0, section_score + keyword_score + impact_score + length_score))

    explanations = [
        {
            "category": "Essential Resume Sections",
            "score": section_score,
            "max": 40,
            "detail": (
                f"Found {len(present_sections)} of 5 core sections ({', '.join(present_sections) or 'None'})."
                + (f" Missing: {', '.join(missing_sections)}." if missing_sections else " All core sections detected.")
            )
        },
        {
            "category": "Technical Keyword Coverage",
            "score": keyword_score,
            "max": 30,
            "detail": f"Detected {skill_count} technical skill keywords in the resume text (3 pts each, up to 30 pts)."
        },
        {
            "category": "Action Verbs & Measurable Impact",
            "score": impact_score,
            "max": 15,
            "detail": f"Found {len(verb_hits)} action verbs and {len(quantified_matches)} quantified metrics/numbers."
        },
        {
            "category": "Length & Readability",
            "score": length_score,
            "max": 15,
            "detail": length_note
        }
    ]

    return {
        "total_score": total_score,
        "section_score": section_score,
        "keyword_score": keyword_score,
        "impact_score": impact_score,
        "length_score": length_score,
        "word_count": word_count,
        "sections": sections,
        "present_sections": present_sections,
        "missing_sections": missing_sections,
        "action_verbs_count": len(verb_hits),
        "metrics_count": len(quantified_matches),
        "explanations": explanations,
    }
