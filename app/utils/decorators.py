from functools import wraps
from flask import session, redirect, url_for, request, flash, g


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session or getattr(g, "current_user", None) is None:
            session.clear()
            flash("Please sign in to access this page.", "warning")
            next_path = request.full_path.rstrip("?") if request.method == "GET" else request.path
            return redirect(url_for("auth.login", next=next_path))
        return f(*args, **kwargs)
    return decorated_function


def guest_only(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" in session and getattr(g, "current_user", None) is not None:
            return redirect(url_for("dashboard.index"))
        return f(*args, **kwargs)
    return decorated_function
