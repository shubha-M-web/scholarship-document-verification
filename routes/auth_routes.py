
"""
Authentication Routes: Student Registration, Login, Profile Management, and Logout.
Supports School (1-10), PUC / 12th, Diploma, Undergraduate, and Postgraduate profiles.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash

from core.auth import (
    verify_password,
    login_required,
    get_current_user,
    get_current_student_profile,
    validate_csrf
)

from core.audit import log_audit
from database import query_db, execute_db

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if session.get("user_id"):
        if session.get("role") == "admin":
            return redirect(url_for("admin.dashboard"))

        return redirect(url_for("student.dashboard"))

    if request.method == "POST":

        validate_csrf()

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = query_db(
            "SELECT * FROM users WHERE email = %s AND is_active = 1",
            (email,),
            one=True
        )

        if user and verify_password(user["password_hash"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["email"] = user["email"]
            session["role"] = user["role"]
            session.permanent = True

            log_audit(
                "USER_LOGIN",
                "users",
                user["id"],
                {"email": email, "role": user["role"]}
            )

            flash(f"Welcome back, {email}!", "success")

            next_url = request.args.get("next")

            if next_url and next_url.startswith("/"):
                return redirect(next_url)

            if user["role"] == "admin":
                return redirect(url_for("admin.dashboard"))

            return redirect(url_for("student.dashboard"))

        else:
            flash(
                "Invalid email or password. Please check your credentials.",
                "danger"
            )

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    if session.get("user_id"):
        return redirect(url_for("student.dashboard"))

    if request.method == "POST":

        validate_csrf()

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Personal details
        full_name = request.form.get("full_name", "").strip()
        dob = request.form.get("dob")
        gender = request.form.get("gender")
        phone = request.form.get("phone", "").strip()
        aadhaar_last_four = request.form.get("aadhaar_last_four", "").strip()
        state = request.form.get("state")
        district = request.form.get("district", "").strip()
        category = request.form.get("category")
        sub_caste = request.form.get("sub_caste", "").strip()
        religion = request.form.get("religion", "").strip()
        is_minority = 1 if request.form.get("is_minority") else 0
        is_pwd = 1 if request.form.get("is_pwd") else 0
        annual_family_income = request.form.get("annual_family_income")

        # Academic / Education details
        education_level = request.form.get("education_level")
        institution_name = request.form.get("institution_name", "").strip()
        board_or_university = request.form.get("board_or_university", "").strip()
        course_name = request.form.get("course_name", "").strip()
        branch_or_specialization = request.form.get("branch_or_specialization", "").strip()
        academic_year = request.form.get("academic_year", "").strip()
        current_year_or_sem = request.form.get("current_year_or_sem", "").strip()
        grading_type = request.form.get("grading_type")
        score_value = request.form.get("score_value")
        register_number = request.form.get("register_number", "").strip()

        # Validation
        if (
            not email or not password or not full_name
            or not dob or not state or not category
            or not annual_family_income
        ):
            flash("Please fill in all mandatory profile fields.", "warning")
            return render_template("auth/register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("auth/register.html")

        existing = query_db(
            "SELECT id FROM users WHERE email = %s",
            (email,),
            one=True
        )

        if existing:
            flash(
                "An account with this email address already exists. Please log in.",
                "danger"
            )
            return render_template("auth/register.html")

        # Create user and profile
        try:

            pwd_hash = generate_password_hash(password, method="scrypt")

            user_id = execute_db("""
                INSERT INTO users (email, password_hash, role, is_active)
                VALUES (%s, %s, 'student', 1)
            """, (email, pwd_hash))

            sp_id = execute_db("""
                INSERT INTO student_profiles (
                    user_id, full_name, dob, gender, phone, aadhaar_last_four,
                    state, district, category, sub_caste, religion,
                    is_minority, is_pwd, annual_family_income,
                    father_name, mother_name
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s
                )
            """, (
                user_id, full_name, dob, gender, phone, aadhaar_last_four,
                state, district, category, sub_caste, religion,
                is_minority, is_pwd, float(annual_family_income),
                request.form.get("father_name", "").strip(),
                request.form.get("mother_name", "").strip()
            ))

            if education_level and institution_name and register_number:

                execute_db("""
                    INSERT INTO education_details (
                        student_profile_id, education_level,
                        institution_name, board_or_university,
                        course_name, branch_or_specialization,
                        academic_year, current_year_or_sem,
                        grading_type, score_value,
                        register_number, is_current
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, 1
                    )
                """, (
                    sp_id, education_level, institution_name,
                    board_or_university, course_name,
                    branch_or_specialization, academic_year,
                    current_year_or_sem, grading_type or "Percentage",
                    float(score_value or 0.0), register_number
                ))

            log_audit(
                "STUDENT_REGISTERED",
                "users",
                user_id,
                {"email": email, "name": full_name}
            )

            # Auto-login
            session["user_id"] = user_id
            session["email"] = email
            session["role"] = "student"
            session.permanent = True

            flash(
                "Registration successful! Your profile has been initialized.",
                "success"
            )

            return redirect(url_for("student.dashboard"))

        except Exception as e:
            flash(f"Error during registration: {str(e)}", "danger")

    return render_template("auth/register.html")


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():

    student = get_current_student_profile()

    if not student and session.get("role") != "admin":
        flash("Student profile not found.", "danger")
        return redirect(url_for("student.dashboard"))

    if request.method == "POST":

        validate_csrf()

        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        aadhaar_last_four = request.form.get("aadhaar_last_four", "").strip()
        state = request.form.get("state")
        district = request.form.get("district", "").strip()
        address = request.form.get("address", "").strip()
        pincode = request.form.get("pincode", "").strip()
        category = request.form.get("category")
        sub_caste = request.form.get("sub_caste", "").strip()
        annual_income = request.form.get("annual_family_income")
        bank_name = request.form.get("bank_name", "").strip()
        bank_account_no = request.form.get("bank_account_no", "").strip()
        bank_ifsc = request.form.get("bank_ifsc", "").strip().upper()

        # Current education
        education_level = request.form.get("education_level")
        institution_name = request.form.get("institution_name", "").strip()
        board_or_university = request.form.get("board_or_university", "").strip()
        course_name = request.form.get("course_name", "").strip()
        branch_or_specialization = request.form.get("branch_or_specialization", "").strip()
        academic_year = request.form.get("academic_year", "").strip()
        current_year_or_sem = request.form.get("current_year_or_sem", "").strip()
        grading_type = request.form.get("grading_type")
        score_value = request.form.get("score_value")
        register_number = request.form.get("register_number", "").strip()

        execute_db("""
            UPDATE student_profiles SET
                full_name = %s,
                phone = %s,
                aadhaar_last_four = %s,
                state = %s,
                district = %s,
                address = %s,
                pincode = %s,
                category = %s,
                sub_caste = %s,
                annual_family_income = %s,
                bank_name = %s,
                bank_account_no = %s,
                bank_ifsc = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
        """, (
            full_name, phone, aadhaar_last_four, state, district, address, pincode,
            category, sub_caste, float(annual_income or 0.0),
            bank_name, bank_account_no, bank_ifsc, student["id"]
        ))

        # Update current education
        if student.get("education"):

            execute_db("""
                UPDATE education_details SET
                    education_level = %s,
                    institution_name = %s,
                    board_or_university = %s,
                    course_name = %s,
                    branch_or_specialization = %s,
                    academic_year = %s,
                    current_year_or_sem = %s,
                    grading_type = %s,
                    score_value = %s,
                    register_number = %s
                WHERE id = %s AND student_profile_id = %s
            """, (
                education_level, institution_name, board_or_university,
                course_name, branch_or_specialization, academic_year,
                current_year_or_sem, grading_type,
                float(score_value or 0.0), register_number,
                student["education"]["id"], student["id"]
            ))

        elif education_level and institution_name and register_number:

            execute_db("""
                INSERT INTO education_details (
                    student_profile_id, education_level,
                    institution_name, board_or_university,
                    course_name, branch_or_specialization,
                    academic_year, current_year_or_sem,
                    grading_type, score_value,
                    register_number, is_current
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, 1
                )
            """, (
                student["id"], education_level, institution_name,
                board_or_university, course_name,
                branch_or_specialization, academic_year,
                current_year_or_sem, grading_type,
                float(score_value or 0.0), register_number
            ))

        log_audit("PROFILE_UPDATED", "student_profiles", student["id"])

        flash("Profile updated successfully!", "success")

        return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html", student=student)


# ============================================================
# ADD PREVIOUS EDUCATION
# ============================================================

@auth_bp.route("/profile/previous-education/add", methods=["POST"])
@login_required
def add_previous_education():

    validate_csrf()

    student = get_current_student_profile()

    if not student:
        flash("Student profile not found.", "danger")
        return redirect(url_for("auth.profile"))

    # Read previous education details
    education_level = request.form.get(
        "previous_education_level", ""
    ).strip()

    institution_name = request.form.get(
        "previous_institution_name", ""
    ).strip()

    board = request.form.get(
        "previous_board_or_university", ""
    ).strip()

    course_name = request.form.get(
        "previous_course_name", ""
    ).strip()

    branch = request.form.get(
        "previous_branch_or_specialization", ""
    ).strip()

    academic_year = request.form.get(
        "previous_academic_year", ""
    ).strip()

    year_or_sem = request.form.get(
        "previous_current_year_or_sem", ""
    ).strip()

    grading_type = request.form.get(
        "previous_grading_type", ""
    ).strip()

    score_value = request.form.get(
        "previous_score_value", ""
    ).strip()

    register_number = request.form.get(
        "previous_register_number", ""
    ).strip()

    # Check required fields
    if not all([
        education_level,
        institution_name,
        course_name,
        academic_year,
        year_or_sem,
        grading_type,
        score_value,
        register_number
    ]):
        flash(
            "Please fill in all required previous education fields.",
            "warning"
        )
        return redirect(url_for("auth.profile"))

    allowed_levels = [
        "Class 1-10",
        "PUC / 12th",
        "Diploma",
        "Undergraduate",
        "Postgraduate",
        "PhD"
    ]

    allowed_grading_types = [
        "Percentage",
        "CGPA",
        "SGPA",
        "GPA"
    ]

    if education_level not in allowed_levels:
        flash("Invalid previous education level.", "danger")
        return redirect(url_for("auth.profile"))

    if grading_type not in allowed_grading_types:
        flash("Invalid grading type.", "danger")
        return redirect(url_for("auth.profile"))

    try:

        score = float(score_value)

        if score < 0:
            raise ValueError("Score cannot be negative.")

        if grading_type == "Percentage" and score > 100:
            raise ValueError("Percentage cannot exceed 100.")

        execute_db("""
            INSERT INTO education_details (
                student_profile_id,
                education_level,
                institution_name,
                board_or_university,
                course_name,
                branch_or_specialization,
                academic_year,
                current_year_or_sem,
                grading_type,
                score_value,
                register_number,
                is_current
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, 0
            )
        """, (
            student["id"],
            education_level,
            institution_name,
            board or None,
            course_name,
            branch or None,
            academic_year,
            year_or_sem,
            grading_type,
            score,
            register_number
        ))

        log_audit(
            "PREVIOUS_EDUCATION_ADDED",
            "education_details",
            student["id"]
        )

        flash(
            "Previous education added successfully!",
            "success"
        )

    except (ValueError, TypeError) as e:

        flash(
            f"Invalid education details: {str(e)}",
            "danger"
        )

    except Exception as e:

        flash(
            f"Could not save previous education: {str(e)}",
            "danger"
        )

    return redirect(url_for("auth.profile"))


@auth_bp.route("/logout")
def logout():

    uid = session.get("user_id")

    if uid:
        log_audit("USER_LOGOUT", "users", uid)

    session.clear()

    flash("You have been signed out successfully.", "info")

    return redirect(url_for("auth.login"))
