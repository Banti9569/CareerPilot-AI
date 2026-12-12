from flask import Blueprint, render_template, request, session, jsonify, flash, redirect, url_for
from app.utils.decorators import login_required
from app.agents.interview_agent import InterviewAgent
from app.models.history import HistoryModel
from app.services.ai_service import AIServiceError, log_gemini_error

interview_bp = Blueprint("interview", __name__)


@interview_bp.route("/interview", methods=["GET", "POST"])
@login_required
def index():
    user_id = session.get("user_id")
    error_message = None
    active_session = None

    if request.method == "POST":
        job_role = request.form.get("job_role", "").strip()
        experience = request.form.get("experience", "Fresher").strip()
        interview_type = request.form.get("interview_type", "Both").strip()

        if not job_role:
            error_message = "Please enter your target job role."
        elif len(job_role) > 120:
            error_message = "Job role must be 120 characters or fewer."
        elif experience not in ("Fresher", "Junior (1-2 Years)", "Mid-Level (3-5 Years)"):
            error_message = "Please choose a valid experience level."
        elif interview_type not in ("Both", "Technical", "HR"):
            error_message = "Please choose a valid interview category."
        else:
            try:
                data = InterviewAgent.generate_interview(job_role, experience, interview_type)
                interview_id = HistoryModel.save_interview(
                    user_id=user_id,
                    role_title=job_role,
                    level=experience,
                    interview_type=interview_type,
                    questions=data.get("questions", []),
                    answers=data.get("answers", []),
                    tips=data.get("tips", []),
                    categories=data.get("categories", [])
                )
                flash("Interview questions generated and saved.", "success")
                return redirect(url_for("interview.view_session", session_id=interview_id))
            except AIServiceError as ai_err:
                error_message = ai_err.message
            except Exception as e:
                log_gemini_error("interview_route", e)
                error_message = "Unable to generate interview questions right now. Please try again."

    past_interviews = HistoryModel.get_interviews(user_id, limit=8)
    if past_interviews and not active_session and not error_message:
        active_session = past_interviews[0]

    return render_template(
        "interview/index.html",
        active_session=active_session,
        past_interviews=past_interviews,
        error_message=error_message
    )


@interview_bp.route("/interview/session/<int:session_id>")
@login_required
def view_session(session_id):
    user_id = session.get("user_id")
    past_interviews = HistoryModel.get_interviews(user_id, limit=10)
    active_session = next((i for i in past_interviews if i["id"] == session_id), None)
    if not active_session:
        flash("Interview session not found.", "warning")
        return redirect(url_for("interview.index"))

    return render_template(
        "interview/index.html",
        active_session=active_session,
        past_interviews=past_interviews,
        error_message=None
    )


@interview_bp.route("/interview/toggle/<int:session_id>/<int:q_index>", methods=["POST"])
@login_required
def toggle_question(session_id, q_index):
    user_id = session.get("user_id")
    practiced_list = HistoryModel.toggle_interview_question(session_id, user_id, q_index)
    return jsonify({"success": True, "practiced": practiced_list})
