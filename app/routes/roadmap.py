from flask import Blueprint, render_template, request, session, jsonify, flash, redirect, url_for
from app.utils.decorators import login_required
from app.agents.learning_agent import LearningAgent
from app.models.history import HistoryModel
from app.services.ai_service import AIServiceError, log_gemini_error

roadmap_bp = Blueprint("roadmap", __name__)


@roadmap_bp.route("/learning", methods=["GET", "POST"])
@roadmap_bp.route("/roadmap", methods=["GET", "POST"])
@login_required
def index():
    user_id = session.get("user_id")
    error_message = None

    if request.method == "POST":
        career = request.form.get("career", "").strip()
        level = request.form.get("level", "Beginner").strip()
        try:
            hours = max(1, min(12, int(request.form.get("hours", 2))))
        except (TypeError, ValueError):
            hours = 2

        if not career:
            error_message = "Please enter your target role."
        elif len(career) > 120:
            error_message = "Target role must be 120 characters or fewer."
        elif level not in ("Beginner", "Intermediate", "Advanced"):
            error_message = "Please select a valid proficiency level."
        else:
            try:
                data = LearningAgent.generate_roadmap(career, level, hours)
                resources = {
                    "youtube": data.get("youtube", []),
                    "websites": data.get("websites", []),
                    "practice": data.get("practice", []),
                }
                roadmap_id = HistoryModel.save_roadmap(
                    user_id=user_id,
                    target_career=data.get("target_career", career),
                    level=level,
                    hours=hours,
                    skills=data.get("skills", []),
                    timeline=data.get("stages", []),
                    resources=resources,
                    final_advice=data.get("final_advice", "")
                )
                flash(f"Learning roadmap saved for {data.get('target_career', career)}.", "success")
                return redirect(url_for("roadmap.view_roadmap", roadmap_id=roadmap_id))
            except AIServiceError as ai_err:
                error_message = ai_err.message
            except Exception as e:
                log_gemini_error("roadmap_route", e)
                error_message = "Unable to generate learning roadmap right now. Please try again."

    roadmap_data = None if error_message else HistoryModel.get_latest_roadmap(user_id)
    past_roadmaps = HistoryModel.get_roadmaps(user_id, limit=6)
    progress = _calc_progress(roadmap_data)

    return render_template(
        "roadmap/index.html",
        roadmap=roadmap_data,
        past_roadmaps=past_roadmaps,
        progress=progress,
        error_message=error_message
    )


@roadmap_bp.route("/learning/<int:roadmap_id>")
@roadmap_bp.route("/roadmap/<int:roadmap_id>")
@login_required
def view_roadmap(roadmap_id):
    user_id = session.get("user_id")
    roadmap_data = HistoryModel.get_roadmap_by_id(roadmap_id, user_id)
    if not roadmap_data:
        flash("Learning roadmap not found.", "warning")
        return redirect(url_for("roadmap.index"))

    past_roadmaps = HistoryModel.get_roadmaps(user_id, limit=6)
    progress = _calc_progress(roadmap_data)

    return render_template(
        "roadmap/index.html",
        roadmap=roadmap_data,
        past_roadmaps=past_roadmaps,
        progress=progress,
        error_message=None
    )


@roadmap_bp.route("/roadmap/toggle/<int:roadmap_id>/<int:step_index>", methods=["POST"])
@login_required
def toggle_step(roadmap_id, step_index):
    user_id = session.get("user_id")
    progress, completed = HistoryModel.toggle_roadmap_step(roadmap_id, user_id, step_index)
    return jsonify({"success": True, "progress": progress, "completed": completed})


def _calc_progress(roadmap_data) -> int:
    if not roadmap_data:
        return 0
    timeline = roadmap_data.get("timeline", [])
    completed = roadmap_data.get("completed_steps", [])
    if not timeline:
        return 0
    return int((len(completed) / len(timeline)) * 100)
