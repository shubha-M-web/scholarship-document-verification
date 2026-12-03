from datetime import date

"""
Admin Dashboard Routes:
- Manage students, scholarships, sources, eligibility rules, document requirements
- Review manual review queue (approve / reject with reasons)
- Audit log viewer
- Deadline monitoring
- Application history
"""
import json
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from core.auth import admin_required, validate_csrf
from core.audit import log_audit
from core.deadline_service import process_upcoming_deadlines
from database import query_db, execute_db

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# DASHBOARD
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    total_students = query_db("SELECT count(*) as c FROM users WHERE role='student'", one=True)["c"]
    total_scholarships = query_db("SELECT count(*) as c FROM scholarships WHERE is_active=1", one=True)["c"]
    total_applications = query_db("SELECT count(*) as c FROM applications", one=True)["c"]
    pending_reviews = query_db("SELECT count(*) as c FROM manual_reviews WHERE status='PENDING'", one=True)["c"]

    # Recent applications
    recent_apps = query_db("""
        SELECT a.application_number, a.status, a.created_at,
               sp.full_name, s.name as scholarship_name
        FROM applications a
        JOIN student_profiles sp ON a.student_profile_id = sp.id
        JOIN scholarships s ON a.scholarship_id = s.id
        ORDER BY a.created_at DESC LIMIT 10
    """)

    # Upcoming deadline count (within 7 days)
    today = date.today()
    deadline_count = query_db("""
        SELECT count(*) as c FROM scholarships
        WHERE is_active=1 AND closing_date BETWEEN %s AND %s
    """, (today.isoformat(), date(today.year, today.month, min(today.day + 7, 28)).isoformat()), one=True)["c"]

    return render_template(
        "admin/dashboard.html",
        total_students=total_students,
        total_scholarships=total_scholarships,
        total_applications=total_applications,
        pending_reviews=pending_reviews,
        recent_apps=recent_apps,
        deadline_count=deadline_count
    )


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# STUDENT MANAGEMENT
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@admin_bp.route("/students")
@admin_required
def students():
    search = request.args.get("q", "").strip()
    if search:
        all_students = query_db("""
            SELECT sp.id, sp.full_name, sp.state, sp.category, sp.annual_family_income,
                   u.email, u.created_at, u.is_active,
                   ed.education_level, ed.institution_name
            FROM student_profiles sp
            JOIN users u ON sp.user_id = u.id
            LEFT JOIN education_details ed ON ed.student_profile_id = sp.id AND ed.is_current=1
            WHERE sp.full_name LIKE %s OR u.email LIKE %s
            ORDER BY sp.full_name
        """, (f"%{search}%", f"%{search}%"))
    else:
        all_students = query_db("""
            SELECT sp.id, sp.full_name, sp.state, sp.category, sp.annual_family_income,
                   u.email, u.created_at, u.is_active,
                   ed.education_level, ed.institution_name
            FROM student_profiles sp
            JOIN users u ON sp.user_id = u.id
            LEFT JOIN education_details ed ON ed.student_profile_id = sp.id AND ed.is_current=1
            ORDER BY sp.full_name
        """)
    return render_template("admin/students.html", students=all_students, search=search)


@admin_bp.route("/students/<int:student_id>")
@admin_required
def student_detail(student_id):
    student = query_db("""
        SELECT sp.*, u.email, u.is_active, u.created_at
        FROM student_profiles sp JOIN users u ON sp.user_id = u.id WHERE sp.id = %s
    """, (student_id,), one=True)
    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("admin.students"))

    edu = query_db("SELECT * FROM education_details WHERE student_profile_id = %s", (student_id,))
    apps = query_db("""
        SELECT a.*, s.name as scholarship_name FROM applications a
        JOIN scholarships s ON a.scholarship_id = s.id
        WHERE a.student_profile_id = %s ORDER BY a.created_at DESC
    """, (student_id,))
    return render_template("admin/student_detail.html", student=student, edu=edu, apps=apps)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHOLARSHIP MANAGEMENT
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@admin_bp.route("/scholarships")
@admin_required
def scholarships():
    all_sch = query_db("""
        SELECT s.*, src.name as source_name,
               (SELECT count(*) FROM applications WHERE scholarship_id = s.id) as app_count
        FROM scholarships s
        LEFT JOIN scholarship_sources src ON s.source_id = src.id
        ORDER BY s.closing_date ASC
    """)
    return render_template("admin/scholarships.html", scholarships=all_sch, today=date.today())


@admin_bp.route("/scholarships/<int:sch_id>")
@admin_required
def scholarship_detail(sch_id):
    sch = query_db("""
        SELECT s.*, src.name as source_name
        FROM scholarships s LEFT JOIN scholarship_sources src ON s.source_id = src.id
        WHERE s.id = %s
    """, (sch_id,), one=True)
    if not sch:
        flash("Scholarship not found.", "danger")
        return redirect(url_for("admin.scholarships"))
    rules = query_db("SELECT * FROM eligibility_rules WHERE scholarship_id = %s", (sch_id,), one=True)
    doc_reqs = query_db("SELECT * FROM scholarship_document_requirements WHERE scholarship_id = %s ORDER BY is_mandatory DESC", (sch_id,))
    apps = query_db("""
        SELECT a.*, sp.full_name FROM applications a
        JOIN student_profiles sp ON a.student_profile_id = sp.id
        WHERE a.scholarship_id = %s ORDER BY a.created_at DESC LIMIT 20
    """, (sch_id,))
    return render_template("admin/scholarship_detail.html", sch=sch, rules=rules, doc_reqs=doc_reqs, apps=apps)


@admin_bp.route("/scholarships/toggle/<int:sch_id>", methods=["POST"])
@admin_required
def toggle_scholarship(sch_id):
    validate_csrf()
    sch = query_db("SELECT is_active FROM scholarships WHERE id = %s", (sch_id,), one=True)
    if sch:
        new_status = 0 if sch["is_active"] else 1
        execute_db("UPDATE scholarships SET is_active = %s WHERE id = %s", (new_status, sch_id))
        log_audit("SCHOLARSHIP_TOGGLED", "scholarships", sch_id, {"new_active": bool(new_status)})
        flash(f"Scholarship {'activated' if new_status else 'deactivated'} successfully.", "success")
    return redirect(url_for("admin.scholarship_detail", sch_id=sch_id))


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# MANUAL DOCUMENT REVIEW QUEUE
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@admin_bp.route("/reviews")
@admin_required
def review_queue():
    reviews = query_db("""
        SELECT mr.id, mr.status, mr.reason_for_review, mr.created_at,
               ad.document_type, ad.original_filename, ad.stored_filename, ad.file_path, ad.id as doc_id,
               vr.overall_status, vr.issues_json,
               sp.full_name, sp.id as student_profile_id,
               s.name as scholarship_name, a.application_number, a.id as app_id
        FROM manual_reviews mr
        JOIN application_documents ad ON mr.application_document_id = ad.id
        JOIN applications a ON ad.application_id = a.id
        JOIN student_profiles sp ON a.student_profile_id = sp.id
        JOIN scholarships s ON a.scholarship_id = s.id
        LEFT JOIN verification_results vr ON vr.application_document_id = ad.id
        WHERE mr.status = 'PENDING'
        ORDER BY mr.created_at ASC
    """)
    return render_template("admin/review_queue.html", reviews=reviews)


@admin_bp.route("/reviews/<int:review_id>/resolve", methods=["POST"])
@admin_required
def resolve_review(review_id):
    validate_csrf()
    action = request.form.get("action")  # 'approve' or 'reject'
    admin_notes = request.form.get("admin_notes", "").strip()

    if action not in ("approve", "reject"):
        flash("Invalid action.", "danger")
        return redirect(url_for("admin.review_queue"))

    review = query_db("""
        SELECT mr.*, ad.application_id, ad.document_type, a.student_profile_id,
               a.id as app_id, sp.user_id
        FROM manual_reviews mr
        JOIN application_documents ad ON mr.application_document_id = ad.id
        JOIN applications a ON ad.application_id = a.id
        JOIN student_profiles sp ON a.student_profile_id = sp.id
        WHERE mr.id = %s
    """, (review_id,), one=True)

    if not review:
        flash("Review record not found.", "danger")
        return redirect(url_for("admin.review_queue"))

    admin = query_db("SELECT id FROM admins WHERE user_id = %s", (session["user_id"],), one=True)
    admin_id = admin["id"] if admin else None

    new_status = "APPROVED" if action == "approve" else "REJECTED"
    ver_status = "VERIFIED" if action == "approve" else "REJECTED"

    execute_db("""
        UPDATE manual_reviews SET status = %s, admin_id = %s, admin_notes = %s,
        resolution_date = CURRENT_TIMESTAMP WHERE id = %s
    """, (new_status, admin_id, admin_notes, review_id))

    execute_db("""
        UPDATE application_documents SET verification_status = %s WHERE id = %s
    """, (ver_status, review["application_document_id"]))

    # Update the separate authenticity status stored in extracted_document_fields.
    authenticity_status = "VERIFIED" if action == "approve" else "REJECTED"

    execute_db("""
        UPDATE extracted_document_fields
        SET authenticity_status = %s
        WHERE application_document_id = %s
    """, (authenticity_status, review["application_document_id"]))

    execute_db("""
        UPDATE verification_results SET overall_status = %s, reviewed_by_admin_id = %s
        WHERE application_document_id = %s
    """, (ver_status, admin_id, review["application_document_id"]))

    # Notify the student
    from core.deadline_service import create_notification
    if action == "approve":
        create_notification(
            user_id=review["user_id"],
            title=f"âœ… Document Approved by Admin",
            message=f"Your {review['document_type'].replace('_', ' ').title()} has been manually reviewed and approved. Notes: {admin_notes or 'None'}",
            notif_type="DOCUMENT_APPROVED",
            action_url=f"/student/application/{review['app_id']}"
        )
    else:
        create_notification(
            user_id=review["user_id"],
            title=f"âŒ Document Rejected by Admin",
            message=f"Your {review['document_type'].replace('_', ' ').title()} was rejected after review. Reason: {admin_notes or 'Not specified'}. Please upload a valid replacement.",
            notif_type="DOCUMENT_REJECTED",
            action_url=f"/student/apply/{review['app_id']}"
        )

    log_audit("MANUAL_REVIEW_RESOLVED", "manual_reviews", review_id,
              {"action": action, "doc_type": review["document_type"], "notes": admin_notes})

    flash(f"Document review {action}d successfully.", "success")
    return redirect(url_for("admin.review_queue"))


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# AUDIT LOGS
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@admin_bp.route("/audit-logs")
@admin_required
def audit_logs():
    page = int(request.args.get("page", 1))
    per_page = 50
    offset = (page - 1) * per_page

    total = query_db("SELECT count(*) as c FROM audit_logs", one=True)["c"]
    logs = query_db("""
        SELECT al.*, u.email FROM audit_logs al
        LEFT JOIN users u ON al.user_id = u.id
        ORDER BY al.timestamp DESC LIMIT %s OFFSET %s
    """, (per_page, offset))

    return render_template("admin/audit_logs.html", logs=logs, page=page,
                           total=total, per_page=per_page)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# DEADLINE NOTIFICATIONS TRIGGER
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@admin_bp.route("/trigger-deadlines", methods=["POST"])
@admin_required
def trigger_deadlines():
    validate_csrf()
    count = process_upcoming_deadlines()
    log_audit("DEADLINE_NOTIFICATIONS_TRIGGERED", "system", None, {"notifications_created": count})
    flash(f"Deadline notifications processed. {count} new notifications created.", "success")
    return redirect(url_for("admin.dashboard"))



