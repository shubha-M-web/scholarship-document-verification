
"""
Smart Scholarship Discovery & Real-Time Document Verification System
Flask Application Entry Point - Phase 1-9 Integration
"""
import os
import logging
import json
from flask import Flask, redirect, url_for, session, render_template
from config import Config, BASE_DIR
from database import init_db, determine_backend

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)


def create_app():
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static"
    )

    # Register JSON parsing filter for Jinja2 templates
    @app.template_filter("fromjson")
    def fromjson_filter(value):
        if not value:
            return []
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return []

    app.secret_key = Config.SECRET_KEY
    app.config["MAX_CONTENT_LENGTH"] = Config.MAX_CONTENT_LENGTH
    app.config["PERMANENT_SESSION_LIFETIME"] = Config.PERMANENT_SESSION_LIFETIME
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # Initialise storage directories
    Config.init_directories()

    # Determine and initialise database backend
    determine_backend()
    init_db()

    # -------------------------------------------------
    # 1. Original scholarship seeding (first run only)
    # -------------------------------------------------
    try:
        from database import query_db

        sc = query_db(
            "SELECT count(*) as c FROM scholarships",
            one=True
        )

        if sc and sc["c"] == 0:
            from seeds.seed_data import seed_all
            seed_all()

    except Exception as e:
        app.logger.exception(
            "Original scholarship auto-seeding failed: %s", e
        )

    # -------------------------------------------------
    # 2. Fictional demo scholarship seeding
    # Runs safely on every startup.
    # Existing DEMO codes are skipped by the seeder.
    # -------------------------------------------------
    try:
        from seeds.demo_scholarships import seed_demo_scholarships
        seed_demo_scholarships()

    except Exception as e:
        app.logger.exception(
            "Demo scholarship seeding failed: %s", e
        )

    # -------------------------------------------------
    # 3. Register application blueprints
    # -------------------------------------------------
    from routes.auth_routes import auth_bp
    from routes.student_routes import student_bp
    from routes.admin_routes import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(admin_bp)

    # -------------------------------------------------
    # 4. Template context: CSRF and current user helpers
    # -------------------------------------------------
    from core.auth import (
        generate_csrf_token,
        get_current_user,
        get_current_student_profile
    )

    @app.context_processor
    def inject_globals():
        user = get_current_user()
        student = None
        notif_count = 0

        if user and user["role"] == "student":
            student = get_current_student_profile(user["id"])

            try:
                from database import query_db as _qdb

                nc = _qdb(
                    """
                    SELECT count(*) as c
                    FROM notifications
                    WHERE user_id = %s AND is_read = 0
                    """,
                    (user["id"],),
                    one=True
                )

                notif_count = nc["c"] if nc else 0

            except Exception:
                app.logger.exception(
                    "Could not retrieve notification count"
                )

        return dict(
            current_user=user,
            current_student=student,
            csrf_token=generate_csrf_token(),
            notif_count=notif_count
        )

    # -------------------------------------------------
    # 5. Root redirect
    # -------------------------------------------------
    @app.route("/")
    def index():
        if session.get("user_id"):
            if session.get("role") == "admin":
                return redirect(url_for("admin.dashboard"))

            return redirect(url_for("student.dashboard"))

        return redirect(url_for("auth.login"))

    # -------------------------------------------------
    # 6. Error handlers
    # -------------------------------------------------
    @app.errorhandler(403)
    def forbidden(e):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def too_large(e):
        return render_template("errors/413.html"), 413

    @app.errorhandler(500)
    def server_error(e):
        return render_template("errors/500.html"), 500

    return app


# -------------------------------------------------
# 7. Application entry point
# -------------------------------------------------
if __name__ == "__main__":
    application = create_app()

    port = int(os.getenv("PORT", 5000))

    application.run(
        host="0.0.0.0",
        port=port,
        debug=True
    )
