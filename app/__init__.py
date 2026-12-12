import os
import hashlib
from datetime import datetime
from flask import Flask, render_template, session, g, flash, redirect, url_for

from app.config import config_by_name
from app.extensions import close_db, generate_csrf_token, validate_csrf
from app.models.schema import init_db
from app.models.user import UserModel

def create_app(config_name="default", config_overrides=None):
    app = Flask(__name__)
    config_obj = config_by_name.get(config_name, config_by_name["default"])
    app.config.from_object(config_obj)
    if config_overrides:
        app.config.update(config_overrides)

    # Log only whether GEMINI_API_KEY is present + safe fingerprint (never log the full key)
    raw_key = app.config.get("GEMINI_API_KEY") or ""
    clean_key = raw_key.strip()
    is_real_key = bool(clean_key and clean_key != "your_gemini_api_key_here")
    print("GEMINI_KEY_FOUND:", is_real_key, flush=True)

    key_len = len(raw_key)
    key_prefix = raw_key[:3] if key_len > 3 else ""
    key_sha8 = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:8] if raw_key else "none"
    print("GEMINI_KEY_INFO:", f"len={key_len}", f"prefix={key_prefix}", f"sha256={key_sha8}", flush=True)

    # Initialize SQLite database & migrations
    init_db(app.config["DB_PATH"])

    # Teardown database connections
    app.teardown_appcontext(close_db)

    # CSRF protection on mutation requests
    @app.before_request
    def csrf_protect():
        validate_csrf()

    # Load authenticated user into request context `g.current_user`
    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        if user_id:
            g.current_user = UserModel.get_by_id(user_id)
        else:
            g.current_user = None

    # Context processors for all templates
    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": generate_csrf_token,
            "current_user": getattr(g, "current_user", None),
            "current_year": datetime.now().year,
            "user_name": session.get("user_name"),
            "user_email": session.get("user_email")
        }

    # Register Blueprints
    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.resume import resume_bp
    from app.routes.career import career_bp
    from app.routes.interview import interview_bp
    from app.routes.roadmap import roadmap_bp
    from app.routes.profile import profile_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(resume_bp)
    app.register_blueprint(career_bp)
    app.register_blueprint(interview_bp)
    app.register_blueprint(roadmap_bp)
    app.register_blueprint(profile_bp)

    # Custom Error Handlers
    @app.errorhandler(400)
    def bad_request(e):
        return render_template("errors/400.html", error=e), 400

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("errors/403.html", error=e), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html", error=e), 404

    @app.errorhandler(413)
    def file_too_large(e):
        flash("File size exceeds the 2 MB limit.", "error")
        return redirect(url_for("resume.index"))

    @app.errorhandler(500)
    def server_error(e):
        return render_template("errors/500.html", error=e), 500

    return app
