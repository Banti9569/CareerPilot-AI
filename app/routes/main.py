from flask import Blueprint, render_template, session, redirect, url_for, g

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if "user_id" in session and getattr(g, "current_user", None) is not None:
        return redirect(url_for("dashboard.index"))
    return render_template("main/index.html")


@main_bp.route("/about")
def about():
    return render_template("main/about.html")
