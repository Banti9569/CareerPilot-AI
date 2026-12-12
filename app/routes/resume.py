import os
from flask import Blueprint, render_template, request, session, redirect, url_for, flash, current_app
from werkzeug.utils import secure_filename
from app.utils.decorators import login_required
from app.utils.validators import validate_pdf_upload
from app.services.resume_parser import extract_text_from_pdf, detect_skills, compute_ats_breakdown
from app.agents.resume_agent import ResumeAgent
from app.models.resume import ResumeModel
from app.services.ai_service import AIServiceError, log_gemini_error

resume_bp = Blueprint("resume", __name__)


@resume_bp.route("/resume", methods=["GET", "POST"])
@login_required
def index():
    user_id = session.get("user_id")
    error_message = None
    analysis = None
    extracted_preview = None
    deterministic_ats = None

    latest = ResumeModel.get_latest(user_id)
    if latest and request.method == "GET":
        analysis = latest

    if request.method == "POST":
        file = request.files.get("resume")
        is_valid, err, safe_filename = validate_pdf_upload(file, max_bytes=2 * 1024 * 1024)

        if not is_valid:
            error_message = err
        else:
            upload_dir = current_app.config.get("RESUME_FOLDER")
            os.makedirs(upload_dir, exist_ok=True)
            saved_path = os.path.join(upload_dir, safe_filename)
            file.save(saved_path)

            extracted_text = extract_text_from_pdf(saved_path)
            if not extracted_text or len(extracted_text.strip()) < 20:
                try:
                    os.remove(saved_path)
                except OSError:
                    pass
                error_message = "Could not extract readable text from this PDF. Please upload a text-based PDF (not an empty file or scanned image)."
            else:
                extracted_preview = extracted_text
                found_skills, _ = detect_skills(extracted_text)
                deterministic_ats = compute_ats_breakdown(extracted_text, found_skills)

                try:
                    result = ResumeAgent.analyze_resume(extracted_text)
                    resume_id = ResumeModel.save(
                        user_id=user_id,
                        filename=secure_filename(file.filename) or "resume.pdf",
                        filepath=saved_path,
                        ats_score=result["ats_score"],
                        skills_found=result["skills"],
                        missing_skills=result["missing_skills"],
                        strengths=result["strengths"],
                        weaknesses=result["weaknesses"],
                        suggestions=result["suggestions"],
                        job_roles=result["job_roles"],
                        education=result["education"],
                        experience=result["experience"],
                        projects=result["projects"],
                        ats_breakdown=result["ats_breakdown"],
                        extracted_text=extracted_text
                    )
                    flash("Resume uploaded and analyzed successfully.", "success")
                    return redirect(url_for("resume.view_report", resume_id=resume_id))
                except AIServiceError as ai_err:
                    error_message = ai_err.message
                except Exception as e:
                    log_gemini_error("resume_route", e)
                    error_message = "An unexpected error occurred while analyzing your resume. Please try again."

    history = ResumeModel.get_by_user(user_id, limit=5)

    return render_template(
        "resume/index.html",
        analysis=analysis,
        history=history,
        error_message=error_message,
        extracted_preview=extracted_preview,
        deterministic_ats=deterministic_ats,
    )


@resume_bp.route("/resume/report/<int:resume_id>")
@login_required
def view_report(resume_id):
    user_id = session.get("user_id")
    report = ResumeModel.get_by_id(resume_id, user_id)
    if not report:
        flash("Resume report not found.", "warning")
        return redirect(url_for("resume.index"))

    history = ResumeModel.get_by_user(user_id, limit=5)
    return render_template("resume/index.html", analysis=report, history=history)


@resume_bp.route("/resume/print/<int:resume_id>")
@login_required
def print_report(resume_id):
    user_id = session.get("user_id")
    report = ResumeModel.get_by_id(resume_id, user_id)
    if not report:
        flash("Resume report not found.", "warning")
        return redirect(url_for("resume.index"))
    return render_template("resume/print.html", report=report)


@resume_bp.route("/ats")
@resume_bp.route("/resume/ats")
@resume_bp.route("/ats/<int:resume_id>")
@login_required
def ats_score(resume_id=None):
    user_id = session.get("user_id")
    if resume_id:
        report = ResumeModel.get_by_id(resume_id, user_id)
    else:
        report = ResumeModel.get_latest(user_id)

    # Compute deterministic breakdown if report exists without saved breakdown (legacy rows)
    breakdown = report.get("ats_breakdown") if report else None
    if report and not breakdown and report.get("extracted_text"):
        found, _ = detect_skills(report["extracted_text"])
        breakdown = compute_ats_breakdown(report["extracted_text"], found)

    history = ResumeModel.get_by_user(user_id, limit=5)
    return render_template("resume/ats.html", report=report, breakdown=breakdown, history=history)
