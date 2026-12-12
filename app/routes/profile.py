from flask import Blueprint, render_template, request, session, redirect, url_for, flash
from app.utils.decorators import login_required
from app.models.user import UserModel
from app.utils.validators import check_password_strength

profile_bp = Blueprint("profile", __name__)


@profile_bp.route("/profile", methods=["GET"])
@login_required
def index():
    user_id = session.get("user_id")
    user = UserModel.get_by_id(user_id)
    if not user:
        session.clear()
        return redirect(url_for("auth.login"))

    profile_completed = UserModel.is_profile_completed(user)
    return render_template("profile/index.html", user=user, profile_completed=profile_completed)


@profile_bp.route("/profile/update", methods=["POST"])
@login_required
def update_profile():
    user_id = session.get("user_id")
    user = UserModel.get_by_id(user_id)
    if not user:
        return redirect(url_for("auth.login"))

    name = request.form.get("name", "").strip()
    degree = request.form.get("degree", "").strip()
    skills = request.form.get("skills", "").strip()
    target_role = request.form.get("target_role", "").strip()
    bio = request.form.get("bio", "").strip()

    if not name or len(name) < 2 or len(name) > 100:
        flash("Name must be between 2 and 100 characters.", "error")
    elif any(len(v) > 300 for v in (degree, skills, target_role)) or len(bio) > 1000:
        flash("Profile fields exceed maximum allowed length.", "error")
    else:
        UserModel.update_profile(
            user_id=user_id,
            name=name,
            degree=degree,
            skills=skills,
            target_role=target_role,
            bio=bio,
        )
        session["user_name"] = name
        flash("Profile updated successfully.", "success")

    return redirect(url_for("profile.index"))


@profile_bp.route("/profile/password", methods=["POST"])
@login_required
def update_password():
    user_id = session.get("user_id")
    user = UserModel.get_by_id(user_id)
    if not user:
        return redirect(url_for("auth.login"))

    current_pwd = request.form.get("current_password", "")
    new_pwd = request.form.get("new_password", "")
    confirm_pwd = request.form.get("confirm_password", "")

    if not UserModel.verify_and_upgrade_password(user, current_pwd):
        flash("Your current password is incorrect.", "error")
    elif not check_password_strength(new_pwd)["is_acceptable"]:
        flash("New password must be at least 8 characters long.", "error")
    elif new_pwd != confirm_pwd:
        flash("New passwords do not match.", "error")
    else:
        UserModel.update_password(user_id, new_pwd)
        flash("Password changed successfully.", "success")

    return redirect(url_for("profile.index"))


@profile_bp.route("/profile/delete", methods=["POST"])
@login_required
def delete_account():
    user_id = session.get("user_id")
    confirm_text = request.form.get("confirm_text", "").strip()

    if confirm_text != "DELETE":
        flash("Please type DELETE in capital letters to confirm account deletion.", "error")
        return redirect(url_for("profile.index"))

    UserModel.delete(user_id)
    session.clear()
    flash("Your account and associated records have been deleted.", "info")
    return redirect(url_for("main.index"))
