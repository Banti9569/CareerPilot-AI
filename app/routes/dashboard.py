from flask import Blueprint, render_template, session, g, url_for
from app.utils.decorators import login_required
from app.models.user import UserModel
from app.models.resume import ResumeModel
from app.models.history import HistoryModel
from app.services.resume_parser import detect_skills, compute_ats_breakdown

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    user_id = session.get("user_id")
    user = getattr(g, "current_user", None) or UserModel.get_by_id(user_id)
    user_name = user["name"] if user else session.get("user_name", "Student")

    # 1. Latest resume & score breakdown (real SQLite data only)
    latest_resume = ResumeModel.get_latest(user_id)
    ats_score = latest_resume["ats_score"] if latest_resume else None
    score_breakdown = latest_resume.get("ats_breakdown") if latest_resume else None
    if latest_resume and not score_breakdown and latest_resume.get("extracted_text"):
        found, _ = detect_skills(latest_resume["extracted_text"])
        score_breakdown = compute_ats_breakdown(latest_resume["extracted_text"], found)

    # 2. Real profile, interview, career, and roadmap records
    profile_completed = UserModel.is_profile_completed(user)
    interviews = HistoryModel.get_interviews(user_id, limit=20)
    total_interviews = len(interviews)
    practiced_questions_count = sum(len(i.get("practiced_indices", [])) for i in interviews)

    latest_roadmap = HistoryModel.get_latest_roadmap(user_id)
    roadmap_progress = None
    roadmap_done_steps = 0
    roadmap_total_steps = 0
    if latest_roadmap:
        roadmap_total_steps = len(latest_roadmap.get("timeline", []))
        roadmap_done_steps = len(latest_roadmap.get("completed_steps", []))
        roadmap_progress = int((roadmap_done_steps / roadmap_total_steps) * 100) if roadmap_total_steps else 0

    latest_career = HistoryModel.get_latest_career_advice(user_id)

    # 3. Genuine Next Steps derived from actual user data
    next_steps = []
    if not latest_resume:
        next_steps.append({
            "title": "Upload your PDF resume",
            "detail": "Get your ATS estimate score, missing keywords, and improvement fixes.",
            "action_label": "Check resume",
            "url": url_for("resume.index"),
        })
    elif latest_resume.get("missing_skills"):
        top_missing = ", ".join(latest_resume["missing_skills"][:3])
        next_steps.append({
            "title": "Review missing resume keywords",
            "detail": f"Consider adding relevant skills you already know, such as: {top_missing}.",
            "action_label": "Open ATS report",
            "url": url_for("resume.ats_score", resume_id=latest_resume["id"]),
        })

    if not profile_completed:
        next_steps.append({
            "title": "Complete your student profile",
            "detail": "Save your degree, skills, and target role so tools prefill your details.",
            "action_label": "Edit profile",
            "url": url_for("profile.index"),
        })

    if not latest_career:
        next_steps.append({
            "title": "Get career advice",
            "detail": "Enter your skills and interests to see suitable job roles.",
            "action_label": "Explore roles",
            "url": url_for("career.index"),
        })

    if not interviews or practiced_questions_count == 0:
        next_steps.append({
            "title": "Practice interview questions",
            "detail": "Generate technical and HR questions with sample answers for your target role.",
            "action_label": "Start practice",
            "url": url_for("interview.index"),
        })

    if not latest_roadmap:
        next_steps.append({
            "title": "Create a learning roadmap",
            "detail": "Generate a step-by-step study plan for your target role.",
            "action_label": "Create roadmap",
            "url": url_for("roadmap.index"),
        })
    elif roadmap_total_steps > roadmap_done_steps:
        next_steps.append({
            "title": f"Continue {latest_roadmap['target_career']} roadmap",
            "detail": f"{roadmap_done_steps} of {roadmap_total_steps} stages completed so far.",
            "action_label": "Open roadmap",
            "url": url_for("roadmap.view_roadmap", roadmap_id=latest_roadmap["id"]),
        })

    # 4. Recent Activity built strictly from saved SQLite records
    recent_activity = []
    if latest_resume:
        recent_activity.append({
            "kind": "Resume",
            "title": f"Checked resume: {latest_resume['filename']}",
            "meta": f"AI/Automated Estimate: {latest_resume['ats_score']}%",
            "date": latest_resume.get("created_at") or "",
            "url": url_for("resume.view_report", resume_id=latest_resume["id"]),
        })
    if latest_career:
        recent_activity.append({
            "kind": "Career",
            "title": f"Career advice: {latest_career.get('career_path') or 'Consultation'}",
            "meta": f"Goal: {latest_career.get('goal') or 'Saved'}",
            "date": latest_career.get("created_at") or "",
            "url": url_for("career.index"),
        })
    if interviews:
        latest_int = interviews[0]
        recent_activity.append({
            "kind": "Interview",
            "title": f"Interview practice: {latest_int['role_title']}",
            "meta": f"{len(latest_int.get('practiced_indices', []))}/{len(latest_int.get('questions', []))} practiced",
            "date": latest_int.get("created_at") or "",
            "url": url_for("interview.view_session", session_id=latest_int["id"]),
        })
    if latest_roadmap:
        recent_activity.append({
            "kind": "Learning",
            "title": f"Learning roadmap: {latest_roadmap['target_career']}",
            "meta": f"{roadmap_done_steps}/{roadmap_total_steps} stages completed",
            "date": latest_roadmap.get("created_at") or "",
            "url": url_for("roadmap.view_roadmap", roadmap_id=latest_roadmap["id"]),
        })

    recent_activity.sort(key=lambda item: str(item.get("date") or ""), reverse=True)

    return render_template(
        "dashboard/index.html",
        user_name=user_name,
        latest_resume=latest_resume,
        ats_score=ats_score,
        total_interviews=total_interviews,
        practiced_questions_count=practiced_questions_count,
        latest_roadmap=latest_roadmap,
        roadmap_progress=roadmap_progress,
        roadmap_done_steps=roadmap_done_steps,
        roadmap_total_steps=roadmap_total_steps,
        score_breakdown=score_breakdown,
        next_steps=next_steps,
        recent_activity=recent_activity,
    )
