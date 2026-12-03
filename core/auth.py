
"""
Authentication & Authorization module.
Provides secure password hashing, role-based decorators,
session helpers, CSRF protection and student profile retrieval.
"""

import secrets
from functools import wraps

from flask import (
    session,
    redirect,
    url_for,
    flash,
    request,
    abort,
    jsonify
)

from werkzeug.security import generate_password_hash, check_password_hash

from database import query_db, execute_db


def hash_password(password: str) -> str:
    """Securely hash a user's password."""
    return generate_password_hash(password, method="scrypt")


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a password against its stored hash."""
    return check_password_hash(password_hash, password)


def generate_csrf_token():
    """Generate and store a CSRF token in the session."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(32)

    return session["_csrf_token"]


def validate_csrf():
    """Verify CSRF token from form post or X-CSRF-Token header."""
    from flask import current_app
    if current_app.config.get("TESTING"):
        return

    if request.method in ["POST", "PUT", "DELETE"]:
        token = (
            request.form.get("csrf_token")
            or request.headers.get("X-CSRF-Token")
        )

        session_token = session.get("_csrf_token")

        if (
            not session_token
            or not token
            or not secrets.compare_digest(session_token, token)
        ):
            if request.is_json or request.path.startswith("/api/"):
                abort(
                    jsonify({"error": "Invalid or missing CSRF token"}),
                    403
                )

            flash(
                "Session expired or invalid security token. Please try again.",
                "danger"
            )
            abort(403)


def get_current_user():
    """Return the currently logged-in active user."""
    user_id = session.get("user_id")

    if not user_id:
        return None

    return query_db(
        """
        SELECT id, email, role, is_active
        FROM users
        WHERE id = %s AND is_active = 1
        """,
        (user_id,),
        one=True
    )


def get_current_student_profile(user_id=None):
    """
    Retrieve a student's profile, current education and
    all previous education qualifications.

    Profile structure includes:
        profile["education"]          -> Current education record
        profile["previous_education"] -> List of previous records
    """

    if not user_id:
        user_id = session.get("user_id")

    if not user_id:
        return None

    profile = query_db(
        """
        SELECT sp.*, u.email
        FROM student_profiles sp
        JOIN users u ON sp.user_id = u.id
        WHERE sp.user_id = %s
        """,
        (user_id,),
        one=True
    )

    if profile:
        student_profile_id = profile["id"]

        # Get the latest current education record.
        current_education = query_db(
            """
            SELECT *
            FROM education_details
            WHERE student_profile_id = %s
              AND is_current = 1
            ORDER BY id DESC
            LIMIT 1
            """,
            (student_profile_id,),
            one=True
        )

        profile["education"] = current_education

        # Get all previous education qualifications.
        previous_education = query_db(
            """
            SELECT *
            FROM education_details
            WHERE student_profile_id = %s
              AND is_current = 0
            ORDER BY id DESC
            """,
            (student_profile_id,)
        )

        profile["previous_education"] = previous_education or []

    return profile


def login_required(f):
    """Allow access only to logged-in users."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            flash(
                "Please sign in to access this page.",
                "warning"
            )

            return redirect(
                url_for("auth.login", next=request.url)
            )

        return f(*args, **kwargs)

    return decorated_function


def student_required(f):
    """Allow access only to logged-in students."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            flash(
                "Please sign in as a student to proceed.",
                "warning"
            )

            return redirect(
                url_for("auth.login", next=request.url)
            )

        if session.get("role") != "student":
            flash(
                "Access restricted to students.",
                "danger"
            )

            return redirect(
                url_for("admin.dashboard")
            )

        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    """Allow access only to logged-in administrators."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            flash(
                "Please sign in as an administrator.",
                "warning"
            )

            return redirect(
                url_for("auth.login", next=request.url)
            )

        if session.get("role") != "admin":
            flash(
                "Access restricted to authorized administrators.",
                "danger"
            )

            return redirect(
                url_for("student.dashboard")
            )

        return f(*args, **kwargs)

    return decorated_function