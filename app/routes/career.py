from flask import Blueprint, render_template, request, session, flash, g
from app.utils.decorators import login_required
from app.agents.career_agent import CareerAgent
from app.models.history import HistoryModel
from app.services.ai_service import AIServiceError, log_gemini_error

career_bp = Blueprint("career", __name__)


@career_bp.route("/career", methods=["GET", "POST"])
@login_required
def index():
    user_id = session.get("user_id")
    user = getattr(g, "current_user", None)
    user_name = user["name"] if user else session.get("user_name", "Student")
    error_message = None
    career_data = None

    form_defaults = {
        "name": user_name,
        "degree": (user["degree"] if user and "degree" in user.keys() and user["degree"] else ""),
        "skills": (user["skills"] if user and "skills" in user.keys() and user["skills"] else ""),
        "interests": "",
        "goal": (user["target_role"] if user and "target_role" in user.keys() and user["target_role"] else ""),
    }

    if request.method == "POST":
        name = request.form.get("name", user_name).strip() or user_name
        degree = request.form.get("degree", "").strip()
        skills = request.form.get("skills", "").strip()
        interests = request.form.get("interests", "").strip()
        goal = request.form.get("goal", "").strip()

        form_defaults = {
            "name": name,
            "degree": degree,
            "skills": skills,
            "interests": interests,
            "goal": goal,
        }

        if not degree or not skills or not interests or not goal:
            error_message = "Please fill in your education, skills, interests, and career goal."
        elif any(len(val) > 300 for val in (name, degree, skills, interests, goal)):
            error_message = "Input fields must be 300 characters or fewer."
        else:
            try:
                data = CareerAgent.get_advice(name, degree, skills, interests, goal)
                HistoryModel.save_career_advice(
                    user_id=user_id,
                    student_name=name,
                    degree=degree,
                    skills=skills,
                    interests=interests,
                    goal=goal,
                    career_path=data.get("career_path", ""),
                    job_roles=data.get("job_roles", []),
                    skills_to_learn=data.get("skills_to_learn", []),
                    expected_salary=data.get("expected_salary", ""),
                    roadmap=data.get("roadmap", []),
                    final_advice=data.get("final_advice", "")
                )
                flash("Personalized career guidance generated and saved.", "success")
                career_data = data
            except AIServiceError as ai_err:
                error_message = ai_err.message
            except Exception as e:
                log_gemini_error("career_route", e)
                error_message = "Unable to generate career guidance right now. Please try again."

    if not career_data and not error_message:
        career_data = HistoryModel.get_latest_career_advice(user_id)

    history = HistoryModel.get_career_advice(user_id, limit=5)

    return render_template(
        "career/index.html",
        career_data=career_data,
        history=history,
        error_message=error_message,
        form_defaults=form_defaults,
    )
