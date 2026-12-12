from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from app.models.user import UserModel
from app.models.reset_token import ResetTokenModel
from app.services.email_service import send_password_reset_email
from app.utils.validators import is_valid_email, check_password_strength, is_safe_redirect_url
from app.utils.decorators import guest_only
from app.extensions import check_rate_limit, record_failed_attempt, clear_failed_attempts

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
@guest_only
def login():
    error = None
    email_val = ""
    next_url = request.form.get("next") or request.args.get("next") or ""

    if request.method == "POST":
        email_val = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        ip = request.remote_addr or "unknown"
        rate_key = f"login_{ip}_{email_val}"

        if not check_rate_limit(rate_key, max_attempts=5, window_seconds=300):
            error = "Too many failed sign-in attempts. Please wait 5 minutes before trying again."
            return render_template("auth/login.html", error=error, email=email_val, next_url=next_url)

        if not email_val or not password:
            error = "Please enter both your email address and password."
            return render_template("auth/login.html", error=error, email=email_val, next_url=next_url)

        user = UserModel.get_by_email(email_val)
        if user and UserModel.verify_and_upgrade_password(user, password):
            clear_failed_attempts(rate_key)
            session.clear()
            session.permanent = remember
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            flash(f"Welcome back, {user['name']}.", "success")

            if is_safe_redirect_url(next_url):
                return redirect(next_url)
            return redirect(url_for("dashboard.index"))
        else:
            record_failed_attempt(rate_key)
            error = "Incorrect email address or password. Please verify your credentials."

    return render_template("auth/login.html", error=error, email=email_val, next_url=next_url)


@auth_bp.route("/register", methods=["GET", "POST"])
@guest_only
def register():
    error = None
    form_data = {"name": "", "email": ""}

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        terms = request.form.get("terms")

        form_data = {"name": name, "email": email}

        if not name or len(name) < 2 or len(name) > 100:
            error = "Please enter your full name (2 to 100 characters)."
        elif not is_valid_email(email):
            error = "Please enter a valid email address."
        elif UserModel.get_by_email(email):
            error = "An account with this email address already exists. Please log in."
        elif not check_password_strength(password)["is_acceptable"]:
            error = "Password must be at least 8 characters long."
        elif password != confirm_password:
            error = "Passwords do not match. Please re-enter."
        elif not terms:
            error = "Please accept the student usage guidelines."
        else:
            user_id = UserModel.create(name=name, email=email, password=password)
            session.clear()
            session["user_id"] = user_id
            session["user_name"] = name
            session["user_email"] = email
            flash("Account created successfully. Welcome to CareerPilot AI.", "success")
            return redirect(url_for("dashboard.index"))

    return render_template("auth/register.html", error=error, form_data=form_data)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@guest_only
def forgot_password():
    message = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if is_valid_email(email):
            user = UserModel.get_by_email(email)
            if user:
                token = ResetTokenModel.create_token(user["id"])
                reset_url = url_for("auth.reset_password", token=token, _external=True)
                send_password_reset_email(email, reset_url)
        # Always show a neutral message so visitors never receive reset links or email existence info
        message = "If an account exists for this email, password reset instructions have been sent. Please check your inbox and spam folder."

    return render_template("auth/forgot_password.html", message=message)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
@guest_only
def reset_password(token):
    user_id = ResetTokenModel.validate_token(token)
    if not user_id:
        flash("This password reset link is invalid or has expired. Please request a new one.", "error")
        return redirect(url_for("auth.forgot_password"))

    error = None
    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not check_password_strength(password)["is_acceptable"]:
            error = "Password must be at least 8 characters long."
        elif password != confirm_password:
            error = "Passwords do not match."
        else:
            UserModel.update_password(user_id, password)
            ResetTokenModel.mark_used(token)
            flash("Your password has been successfully reset. Please log in with your new password.", "success")
            return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", error=error, token=token)


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
