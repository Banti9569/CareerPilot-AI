import io
import json
from unittest.mock import patch
from app.utils.validators import validate_pdf_upload
from app.services.resume_parser import detect_skills, compute_ats_breakdown
from app.services.ai_service import AIServiceError
from app.models.resume import ResumeModel
from app.models.history import HistoryModel


def _make_minimal_pdf_bytes(text: str) -> bytes:
    """Create a minimal valid text-based PDF in memory readable by PyPDF2."""
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    return bytes(out)


def test_public_routes(client):
    home = client.get("/")
    assert home.status_code == 200
    assert b"Build Your Career. One Step at a Time." in home.data
    assert b"Check my resume" in home.data
    assert b"Example" in home.data
    assert b"How it works" in home.data
    assert b"Everything You Need to Move Forward" in home.data
    assert b"Resume Check" in home.data
    assert b"Career Advice" in home.data
    assert b"Interview Practice" in home.data
    assert b"Learning Roadmap" in home.data
    assert b"Log in" in home.data
    assert b"Sign up" in home.data
    assert b"Job Recommendations" not in home.data

    for route in ["/about", "/login", "/register", "/forgot-password"]:
        res = client.get(route)
        assert res.status_code == 200
        assert b"Job Recommendations" not in res.data


def test_protected_routes_unauthenticated(client):
    routes = ["/dashboard", "/resume", "/ats", "/career", "/interview", "/learning", "/roadmap", "/profile"]
    for r in routes:
        res = client.get(r, follow_redirects=False)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]


def test_jobs_route_removed(auth_client):
    res = auth_client.get("/jobs")
    assert res.status_code == 404


def test_authenticated_pages_and_sidebar(auth_client):
    expected_titles = {
        "/dashboard": b'<div class="page-title">Dashboard</div>',
        "/resume": b'<div class="page-title">Resume</div>',
        "/ats": b'<div class="page-title">Resume</div>',
        "/career": b'<div class="page-title">Career</div>',
        "/interview": b'<div class="page-title">Interview</div>',
        "/learning": b'<div class="page-title">Roadmap</div>',
        "/roadmap": b'<div class="page-title">Roadmap</div>',
        "/profile": b'<div class="page-title">Profile</div>',
    }
    for r, expected_title in expected_titles.items():
        res = auth_client.get(r)
        assert res.status_code == 200, f"Route {r} returned {res.status_code}"
        assert expected_title in res.data, f"Route {r} missing topbar title {expected_title}"
        assert b"Job Recommendations" not in res.data
        assert b"Apply Now" not in res.data
        assert b"profileDropdownBtn" not in res.data
        assert b"Profile" in res.data
        assert b"Log out" in res.data

    dash = auth_client.get("/dashboard")
    assert b"Welcome back, Test User" in dash.data
    assert b"Upload new resume" in dash.data
    assert b"Latest Resume Score" in dash.data
    assert b"Interview Count" in dash.data
    assert b"Roadmap Progress" in dash.data
    assert b"Score Breakdown" in dash.data
    assert b"Next Steps" in dash.data
    assert b"Recent Activity" in dash.data
    assert b"No resume uploaded yet" in dash.data


def test_custom_404_page(client):
    res = client.get("/this-route-definitely-does-not-exist")
    assert res.status_code == 404
    assert b"Page Not Found" in res.data


def test_pdf_upload_validator():
    text_file = io.BytesIO(b"Hello world text")
    text_file.filename = "document.txt"
    is_valid, err, _ = validate_pdf_upload(text_file)
    assert not is_valid
    assert "Only PDF" in err

    fake_pdf = io.BytesIO(b"Not a real PDF file")
    fake_pdf.filename = "fake.pdf"
    is_valid, err, _ = validate_pdf_upload(fake_pdf)
    assert not is_valid
    assert "does not appear to be a valid PDF" in err

    valid_pdf = io.BytesIO(b"%PDF-1.4 sample pdf content")
    valid_pdf.filename = "my_resume.pdf"
    is_valid, err, safe_name = validate_pdf_upload(valid_pdf)
    assert is_valid
    assert safe_name.endswith("my_resume.pdf")

    big_pdf = io.BytesIO(b"%PDF-1.4 " + b"A" * (2 * 1024 * 1024 + 10))
    big_pdf.filename = "huge.pdf"
    is_valid, err, _ = validate_pdf_upload(big_pdf)
    assert not is_valid
    assert "2 MB" in err


def test_deterministic_ats_scoring():
    sample = (
        "Alex Kumar alex@example.com +91 9876543210 "
        "Education B.Tech Computer Science CGPA 8.6 "
        "Skills Python Flask SQL Git Docker HTML CSS "
        "Experience Software Intern improved API speed by 30% "
        "Projects CareerPilot Web App github.com/alex/careerpilot"
    )
    skills1, _ = detect_skills(sample)
    bd1 = compute_ats_breakdown(sample, skills1)
    bd2 = compute_ats_breakdown(sample, skills1)
    assert bd1["total_score"] == bd2["total_score"]
    assert 0 < bd1["total_score"] <= 100
    assert bd1["sections"]["Contact Info"] is True
    assert bd1["sections"]["Education"] is True
    assert bd1["sections"]["Projects"] is True


def test_profile_completion_updates_dashboard(auth_client):
    res = auth_client.post("/profile/update", data={
        "name": "Test User",
        "degree": "B.Tech CSE",
        "skills": "Python, Flask, SQL",
        "target_role": "Backend Engineer",
        "bio": "Final year student"
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Profile Completed" in res.data

    dash = auth_client.get("/dashboard")
    assert b"Complete your student profile" not in dash.data


def test_resume_upload_and_ats_persistence(auth_client, app, tmp_path):
    app.config["RESUME_FOLDER"] = str(tmp_path)
    pdf_bytes = _make_minimal_pdf_bytes(
        "Education B.Tech CSE Skills Python Flask SQL Git Projects Web Portal Experience Intern alex@example.com"
    )
    mock_ai_json = json.dumps({
        "skills": ["Python", "Flask", "SQL"],
        "education": ["B.Tech CSE"],
        "experience": ["Software Intern"],
        "projects": ["Web Portal"],
        "strengths": ["Clear technical stack"],
        "weaknesses": ["Add measurable outcomes"],
        "missing_skills": ["Docker", "Unit Testing"],
        "suggestions": ["Include metrics for internship impact"],
        "job_roles": ["Python Developer"]
    })

    with patch("app.agents.resume_agent.generate_ai", return_value=mock_ai_json):
        res = auth_client.post(
            "/resume",
            data={"resume": (io.BytesIO(pdf_bytes), "student_resume.pdf")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
    assert res.status_code == 200
    assert b"student_resume.pdf" in res.data
    assert b"B.Tech CSE" in res.data
    assert b"Web Portal" in res.data

    ats_res = auth_client.get("/ats")
    assert ats_res.status_code == 200
    assert b"Why This Score Was Assigned" in ats_res.data

    with app.app_context():
        latest = ResumeModel.get_latest(1)
        assert latest is not None
        assert latest["filename"] == "student_resume.pdf"


def test_career_interview_learning_and_gemini_error_handling(auth_client, app):
    # 1. Gemini failure should NOT crash or save fake hardcoded results
    with patch("app.agents.career_agent.generate_ai", side_effect=AIServiceError("Gemini quota reached.")):
        err_res = auth_client.post("/career", data={
            "name": "Test User",
            "degree": "B.Tech CSE",
            "skills": "Python",
            "interests": "Backend",
            "goal": "Software Engineer"
        })
        assert err_res.status_code == 200
        assert b"Gemini quota reached." in err_res.data

    # 2. Career advice success saves to SQLite
    career_json = json.dumps({
        "career_path": "Backend Python Engineer",
        "job_roles": ["Python Developer", "Backend Engineer"],
        "skills_to_learn": ["Docker", "PostgreSQL"],
        "expected_salary": "6-10 LPA",
        "roadmap": ["Step 1: APIs", "Step 2: Databases"],
        "final_advice": "Build two REST API projects."
    })
    with patch("app.agents.career_agent.generate_ai", return_value=career_json):
        c_res = auth_client.post("/career", data={
            "name": "Test User",
            "degree": "B.Tech CSE",
            "skills": "Python, Flask",
            "interests": "APIs",
            "goal": "Backend Engineer"
        })
        assert c_res.status_code == 200
        assert b"Backend Python Engineer" in c_res.data

    # 3. Interview generation & toggle saves to SQLite (also test safe inline `code` formatting)
    int_json = json.dumps({
        "items": [
            {"category": "Technical", "question": "Explain `REST` APIs.", "answer": "Use `GET` and `<script>alert(1)</script>` safely.", "tip": "Mention `200` status codes."},
            {"category": "HR", "question": "Tell me about a challenge.", "answer": "Use STAR format.", "tip": "Stay concise."}
        ]
    })
    with patch("app.agents.interview_agent.generate_ai", return_value=int_json):
        i_res = auth_client.post("/interview", data={
            "job_role": "Backend Engineer",
            "experience": "Fresher",
            "interview_type": "Both"
        }, follow_redirects=True)
        assert i_res.status_code == 200
        assert b"Explain <code>REST</code> APIs." in i_res.data
        assert b"Use <code>GET</code>" in i_res.data
        assert b"<script>alert(1)</script>" not in i_res.data
        assert b"<code>200</code>" in i_res.data
        assert b"HR" in i_res.data

    with app.app_context():
        sessions = HistoryModel.get_interviews(1)
        assert len(sessions) == 1
        sid = sessions[0]["id"]

    t_res = auth_client.post(f"/interview/toggle/{sid}/0")
    assert t_res.status_code == 200
    assert t_res.get_json()["practiced"] == [0]

    # 4. Learning roadmap generation & stage toggle saves to SQLite
    road_json = json.dumps({
        "target_career": "Backend Engineer",
        "skills": ["Python", "SQL", "Docker"],
        "stages": [
            {"stage": "Stage 1: Python & Git", "topics": ["OOP", "Git branching"], "skills": ["Python", "Git"], "project": "CLI Task Tracker"},
            {"stage": "Stage 2: Flask & SQL", "topics": ["Routing", "SQLite"], "skills": ["Flask", "SQL"], "project": "Notes API"}
        ],
        "youtube": ["freeCodeCamp"],
        "websites": ["roadmap.sh"],
        "practice": ["LeetCode"],
        "final_advice": "Code daily."
    })
    with patch("app.agents.learning_agent.generate_ai", return_value=road_json):
        r_res = auth_client.post("/learning", data={
            "career": "Backend Engineer",
            "level": "Beginner",
            "hours": "2"
        }, follow_redirects=True)
        assert r_res.status_code == 200
        assert b"Stage 1: Python &amp; Git" in r_res.data
        assert b"CLI Task Tracker" in r_res.data

    with app.app_context():
        rm = HistoryModel.get_latest_roadmap(1)
        assert rm is not None
        rid = rm["id"]

    rt_res = auth_client.post(f"/roadmap/toggle/{rid}/0")
    assert rt_res.status_code == 200
    assert rt_res.get_json()["progress"] == 50

    # Verify Dashboard reflects real Interview & Roadmap data
    dash = auth_client.get("/dashboard")
    assert b"Interview practice: Backend Engineer" in dash.data
    assert b"Learning roadmap: Backend Engineer" in dash.data
    assert b"Practice interview questions" not in dash.data


def test_inline_code_filter_escapes_html(app):
    rendered = app.jinja_env.filters["inline_code"]("Run `SELECT *` and <img src=x onerror=alert(1)> or `<b>tag</b>`")
    html = str(rendered)
    assert "<code>SELECT *</code>" in html
    assert "<img" not in html
    assert "&lt;img" in html
    assert "<code>&lt;b&gt;tag&lt;/b&gt;</code>" in html


def test_invalid_inputs_and_empty_pdf_rejected(auth_client, app, tmp_path):
    app.config["RESUME_FOLDER"] = str(tmp_path)
    # Empty/invalid PDF upload
    empty_pdf = io.BytesIO(b"%PDF-1.4")
    empty_pdf.filename = "empty.pdf"
    r_res = auth_client.post(
        "/resume",
        data={"resume": (empty_pdf, "empty.pdf")},
        content_type="multipart/form-data",
    )
    assert r_res.status_code == 200
    assert b"Could not extract readable text" in r_res.data

    # Invalid career form (missing fields)
    c_res = auth_client.post("/career", data={"name": "Test", "degree": "", "skills": "", "interests": "", "goal": ""})
    assert c_res.status_code == 200
    assert b"Please fill in your education, skills, interests, and career goal." in c_res.data

    # Invalid interview category
    i_res = auth_client.post("/interview", data={"job_role": "Developer", "experience": "Fresher", "interview_type": "InvalidCat"})
    assert i_res.status_code == 200
    assert b"Please choose a valid interview category." in i_res.data

    # Empty roadmap target role
    l_res = auth_client.post("/learning", data={"career": "", "level": "Beginner", "hours": "2"})
    assert l_res.status_code == 200
    assert b"Please enter your target role." in l_res.data
