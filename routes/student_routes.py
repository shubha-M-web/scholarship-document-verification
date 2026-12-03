
"""
Student-facing routes: Dashboard, Scholarship Discovery, Eligibility Matching,
Application workflow, Real-time document upload & verification, Notifications.
"""

import os
import json
import uuid
import secrets
from datetime import datetime, date, timedelta
from pathlib import Path

from flask import (
    Blueprint, render_template, request, redirect, url_for,
    flash, session, jsonify, send_from_directory, abort
)
from werkzeug.utils import secure_filename

from core.auth import (
    student_required,
    get_current_student_profile,
    validate_csrf
)
from core.audit import log_audit
from core.eligibility_engine import (
    evaluate_student_eligibility,
    get_dynamic_document_checklist
)
from core.ocr_engine import process_document
from core.doc_extractors import (
    extract_document_info,
    classify_document_type
)
from core.verification_engine import verify_document_against_profile
from core.deadline_service import (
    create_notification,
    trigger_verification_notifications
)
from database import query_db, execute_db
from config import Config


student_bp = Blueprint("student", __name__, url_prefix="/student")

ALLOWED_EXTENSIONS = Config.ALLOWED_EXTENSIONS
UPLOAD_FOLDER = Config.UPLOAD_FOLDER


# ─────────────────────────────────────────────────────────────────────────────
# HELPER FUNCTIONS
# ─────────────────────────────────────────────────────────────────────────────

def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def normalize_date(value):
    """
    Convert database date values into Python date objects.

    Supports:
    - datetime.date
    - datetime.datetime
    - ISO date strings (YYYY-MM-DD)
    - None
    """
    if value is None:
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if isinstance(value, str):
        return date.fromisoformat(value)

    raise TypeError(
        f"Unsupported date type: {type(value).__name__}"
    )


def get_student_or_404():
    profile = get_current_student_profile()

    if not profile:
        flash(
            "Student profile not found. Please complete your registration.",
            "warning"
        )
        return abort(redirect(url_for("auth.profile")))

    return profile


# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────

@student_bp.route("/dashboard")
@student_required
def dashboard():

    student = get_current_student_profile()
    user_id = session["user_id"]

    # Unread notification count
    notif_count = query_db(
        """
        SELECT count(*) as c
        FROM notifications
        WHERE user_id = %s AND is_read = 0
        """,
        (user_id,),
        one=True
    )

    # Recent applications
    recent_apps = query_db(
        """
        SELECT
            a.*,
            s.name as scholarship_name,
            s.closing_date,
            s.scholarship_amount
        FROM applications a
        JOIN scholarships s ON a.scholarship_id = s.id
        WHERE a.student_profile_id = %s
        ORDER BY a.updated_at DESC
        LIMIT 5
        """,
        (student["id"],)
    ) if student else []

    # Scholarships closing within the next 7 days
    today = date.today()
    seven_days_later = today + timedelta(days=7)

    urgent = query_db(
        """
        SELECT
            s.id,
            s.name,
            s.closing_date,
            s.provider,
            s.scholarship_amount
        FROM scholarships s
        WHERE s.is_active = 1
          AND s.closing_date BETWEEN %s AND %s
        ORDER BY s.closing_date ASC
        """,
        (today, seven_days_later)
    ) if student else []

    # Quick eligibility count
    eligible_count = 0

    if student:
        results = evaluate_student_eligibility(student)

        eligible_count = sum(
            1 for r in results
            if r["match_status"] == "ELIGIBLE"
        )

    return render_template(
        "student/dashboard.html",
        student=student,
        notif_count=notif_count["c"] if notif_count else 0,
        recent_apps=recent_apps,
        urgent_scholarships=urgent,
        eligible_count=eligible_count
    )


# ─────────────────────────────────────────────────────────────────────────────
# SCHOLARSHIP DISCOVERY & ELIGIBILITY
# ─────────────────────────────────────────────────────────────────────────────

@student_bp.route("/scholarships")
@student_required
def scholarships():

    student = get_current_student_profile()
    filter_status = request.args.get("filter", "all")

    all_results = (
        evaluate_student_eligibility(student)
        if student else []
    )

    if filter_status == "eligible":

        display = [
            r for r in all_results
            if r["match_status"] == "ELIGIBLE"
        ]

    elif filter_status == "potential":

        display = [
            r for r in all_results
            if r["match_status"] == "POTENTIAL_MATCH"
        ]

    elif filter_status == "ineligible":

        display = [
            r for r in all_results
            if r["match_status"] == "INELIGIBLE"
        ]

    else:
        display = all_results

    eligible_count = sum(
        1 for r in all_results
        if r["match_status"] == "ELIGIBLE"
    )

    potential_count = sum(
        1 for r in all_results
        if r["match_status"] == "POTENTIAL_MATCH"
    )

    ineligible_count = sum(
        1 for r in all_results
        if r["match_status"] == "INELIGIBLE"
    )

    return render_template(
        "student/scholarships.html",
        student=student,
        results=display,
        filter_status=filter_status,
        eligible_count=eligible_count,
        potential_count=potential_count,
        ineligible_count=ineligible_count,
        total_count=len(all_results)
    )


@student_bp.route("/scholarships/<int:scholarship_id>")
@student_required
def scholarship_detail(scholarship_id):

    student = get_current_student_profile()

    scholarship = query_db(
        """
        SELECT
            s.*,
            src.name as source_name,
            src.source_type,
            src.base_url
        FROM scholarships s
        LEFT JOIN scholarship_sources src
            ON s.source_id = src.id
        WHERE s.id = %s AND s.is_active = 1
        """,
        (scholarship_id,),
        one=True
    )

    if not scholarship:
        flash(
            "Scholarship not found or no longer active.",
            "danger"
        )
        return redirect(url_for("student.scholarships"))

    eligibility = (
        evaluate_student_eligibility(student, scholarship_id)
        if student else None
    )

    checklist = (
        get_dynamic_document_checklist(scholarship_id, student)
        if student else []
    )

    # Existing application
    existing_app = None

    if student:
        existing_app = query_db(
            """
            SELECT *
            FROM applications
            WHERE student_profile_id = %s
              AND scholarship_id = %s
            ORDER BY id DESC
            LIMIT 1
            """,
            (student["id"], scholarship_id),
            one=True
        )

    return render_template(
        "student/scholarship_detail.html",
        scholarship=scholarship,
        eligibility=eligibility,
        checklist=checklist,
        existing_app=existing_app,
        student=student
    )


# ─────────────────────────────────────────────────────────────────────────────
# APPLICATION WORKFLOW
# ─────────────────────────────────────────────────────────────────────────────

@student_bp.route(
    "/apply/<int:scholarship_id>",
    methods=["GET", "POST"]
)
@student_required
def apply(scholarship_id):

    student = get_current_student_profile()

    scholarship = query_db(
        """
        SELECT *
        FROM scholarships
        WHERE id = %s AND is_active = 1
        """,
        (scholarship_id,),
        one=True
    )

    if not scholarship:
        flash("Scholarship not found.", "danger")
        return redirect(url_for("student.scholarships"))

    # ── FIXED CLOSING DATE COMPARISON ─────────────────────────────────────

    closing_date = normalize_date(scholarship.get("closing_date"))

    if closing_date and closing_date < date.today():

        flash(
            "This scholarship's application window has closed.",
            "warning"
        )

        return redirect(
            url_for(
                "student.scholarship_detail",
                scholarship_id=scholarship_id
            )
        )

    # ── GET OR CREATE DRAFT APPLICATION ──────────────────────────────────

    app = query_db(
        """
        SELECT *
        FROM applications
        WHERE student_profile_id = %s
          AND scholarship_id = %s
        ORDER BY id DESC
        LIMIT 1
        """,
        (student["id"], scholarship_id),
        one=True
    )

    if not app:

        # Create new draft
        app_number = (
            f"APP{date.today().strftime('%Y%m%d')}"
            f"{secrets.token_hex(4).upper()}"
        )

        edu = student.get("education") or {}

        academic_year = (
            edu.get("academic_year")
            or date.today().strftime("%Y")
            + "-"
            + str(int(date.today().strftime("%Y")) + 1)
        )

        app_id = execute_db(
            """
            INSERT INTO applications (
                application_number,
                student_profile_id,
                scholarship_id,
                academic_year,
                status,
                submission_mode
            )
            VALUES (%s, %s, %s, %s, 'DRAFT', %s)
            """,
            (
                app_number,
                student["id"],
                scholarship_id,
                academic_year,
                scholarship.get("application_mode", "INTERNAL")
            )
        )

        log_audit(
            "APPLICATION_STARTED",
            "applications",
            app_id,
            {
                "scholarship": scholarship["code"],
                "student": student["full_name"]
            }
        )

        create_notification(
            user_id=session["user_id"],
            title=f"Application Started: {scholarship['name'][:60]}",
            message=(
                "Your application draft has been created. "
                "Please upload all required documents."
            ),
            notif_type="APPLICATION_STARTED",
            action_url=f"/student/apply/{scholarship_id}"
        )

        app = query_db(
            "SELECT * FROM applications WHERE id = %s",
            (app_id,),
            one=True
        )

    # ── LOAD DYNAMIC DOCUMENT CHECKLIST ──────────────────────────────────

    checklist = get_dynamic_document_checklist(
        scholarship_id,
        student
    )

    # ── LOAD ALREADY-UPLOADED DOCUMENTS ──────────────────────────────────

    uploaded_docs = query_db(
        """
        SELECT
            ad.*,
            vr.overall_status as ver_status,
            vr.issues_json,
            vr.checks_summary_json
        FROM application_documents ad
        LEFT JOIN verification_results vr
            ON vr.application_document_id = ad.id
        WHERE ad.application_id = %s
        ORDER BY ad.id DESC
        """,
        (app["id"],)
    )

    # Map document type -> uploaded document
    uploaded_map = {}

    for doc in uploaded_docs:

        dt = doc["document_type"]

        if dt not in uploaded_map:
            uploaded_map[dt] = doc

    # ── DETERMINE APPLICATION READINESS ──────────────────────────────────

    mandatory_types = {
        item["document_type"]
        for item in checklist
        if item["is_mandatory"]
    }

    all_clear = True
    readiness_issues = []

    for doc_type in mandatory_types:

        up = uploaded_map.get(doc_type)

        if not up:

            all_clear = False

            readiness_issues.append(
                f"Missing: {doc_type.replace('_', ' ').title()}"
            )

        elif up.get("ver_status") == "REJECTED":

            all_clear = False

            readiness_issues.append(
                f"Verification failed: "
                f"{doc_type.replace('_', ' ').title()} "
                f"— Upload a replacement."
            )

        elif up.get("ver_status") in ("PENDING", "UNVERIFIED"):

            all_clear = False

            readiness_issues.append(
                f"Pending verification: "
                f"{doc_type.replace('_', ' ').title()}"
            )

    eligibility_result = evaluate_student_eligibility(
        student,
        scholarship_id
    )

    rules = query_db(
        """
        SELECT *
        FROM eligibility_rules
        WHERE scholarship_id = %s
        """,
        (scholarship_id,),
        one=True
    )

    return render_template(
        "student/apply.html",
        scholarship=scholarship,
        app=app,
        checklist=checklist,
        uploaded_map=uploaded_map,
        all_clear=all_clear,
        readiness_issues=readiness_issues,
        eligibility=eligibility_result,
        rules=rules,
        student=student
    )


# ─────────────────────────────────────────────────────────────────────────────
# REAL-TIME DOCUMENT UPLOAD & VERIFICATION (AJAX ENDPOINT)
# ─────────────────────────────────────────────────────────────────────────────

@student_bp.route(
    "/upload-document/<int:app_id>",
    methods=["POST"]
)
@student_required
def upload_document(app_id):

    student = get_current_student_profile()

    app = query_db(
        """
        SELECT
            a.*,
            s.id as scholarship_id
        FROM applications a
        JOIN scholarships s
            ON a.scholarship_id = s.id
        WHERE a.id = %s
          AND a.student_profile_id = %s
        """,
        (app_id, student["id"]),
        one=True
    )

    if not app:

        return jsonify({
            "success": False,
            "error": "Application not found or not authorised."
        }), 404

    if app["status"] == "SUBMITTED":

        return jsonify({
            "success": False,
            "error": "Cannot modify a submitted application."
        }), 400

    doc_type = request.form.get(
        "document_type", ""
    ).strip().upper()

    if not doc_type:

        return jsonify({
            "success": False,
            "error": "Document type not specified."
        }), 400

    if (
        "file" not in request.files
        or request.files["file"].filename == ""
    ):

        return jsonify({
            "success": False,
            "error": "No file selected for upload."
        }), 400

    file = request.files["file"]

    if not allowed_file(file.filename):

        return jsonify({
            "success": False,
            "error": (
                "Invalid file type. Allowed: "
                f"{', '.join(ALLOWED_EXTENSIONS).upper()}"
            )
        }), 400

    # Determine upload version
    existing = query_db(
        """
        SELECT MAX(upload_version) as max_v
        FROM application_documents
        WHERE application_id = %s
          AND document_type = %s
        """,
        (app_id, doc_type),
        one=True
    )

    version = (
        (existing["max_v"] or 0) + 1
        if existing else 1
    )

    # Save file securely
    orig_name = secure_filename(file.filename)

    ext = orig_name.rsplit(".", 1)[-1].lower()

    stored_name = (
        f"{uuid.uuid4().hex}_"
        f"{doc_type.lower()}_v{version}.{ext}"
    )

    student_folder = UPLOAD_FOLDER / str(student["id"])

    student_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    file_path = student_folder / stored_name

    file.save(str(file_path))

    file_size = file_path.stat().st_size

    mime_map = {
        "pdf": "application/pdf",
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg"
    }

    mime = mime_map.get(
        ext,
        "application/octet-stream"
    )

    # Insert document record
    doc_id = execute_db(
        """
        INSERT INTO application_documents (
            application_id,
            document_type,
            original_filename,
            stored_filename,
            file_path,
            file_size_bytes,
            mime_type,
            upload_version,
            ocr_status,
            verification_status
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, 'PROCESSING', 'UNVERIFIED'
        )
        """,
        (
            app_id,
            doc_type,
            orig_name,
            stored_name,
            str(file_path),
            file_size,
            mime,
            version
        )
    )

    log_audit(
        "DOCUMENT_UPLOADED",
        "application_documents",
        doc_id,
        {
            "doc_type": doc_type,
            "version": version,
            "app_id": app_id
        }
    )

    # ── REAL-TIME OCR + VERIFICATION ─────────────────────────────────────

    try:

        ocr_result = process_document(str(file_path))

        raw_text = ocr_result.get("raw_text", "")
        ocr_confidence = ocr_result.get("confidence", 0.0)
        has_qr = ocr_result.get("has_qr", False)
        qr_data = ocr_result.get("qr_data", "")

        # ── UNREADABLE DOCUMENT ──────────────────────────────────────────

        if not raw_text or len(raw_text.strip()) < 20:

            execute_db(
                """
                UPDATE application_documents
                SET ocr_status = 'UNREADABLE',
                    verification_status = 'MANUAL_REVIEW'
                WHERE id = %s
                """,
                (doc_id,)
            )

            execute_db(
                """
                INSERT INTO extracted_document_fields (
                    application_document_id,
                    raw_ocr_text,
                    extraction_confidence,
                    authenticity_status
                )
                VALUES (%s, %s, %s, 'NOT_INDEPENDENTLY_VERIFIED')
                """,
                (
                    doc_id,
                    raw_text,
                    ocr_confidence
                )
            )

            issues = [{
                "code": "UNREADABLE_DOCUMENT",
                "severity": "WARNING",
                "field": "document",
                "message": (
                    "Document is unreadable or too low quality "
                    "for automated OCR."
                ),
                "recommendation": (
                    "Upload a clear, high-resolution scan "
                    "or photo of the document."
                )
            }]

            execute_db(
                """
                INSERT INTO verification_results (
                    application_document_id,
                    overall_status,
                    issues_json,
                    checks_summary_json
                )
                VALUES (%s, 'MANUAL_REVIEW', %s, %s)
                """,
                (
                    doc_id,
                    json.dumps(issues),
                    json.dumps({})
                )
            )

            execute_db(
                """
                INSERT INTO manual_reviews (
                    application_document_id,
                    status,
                    reason_for_review
                )
                VALUES (
                    %s,
                    'PENDING',
                    'Automated OCR extraction failed due to low image quality.'
                )
                """,
                (doc_id,)
            )

            trigger_verification_notifications(
                session["user_id"],
                doc_type,
                {
                    "overall_status": "MANUAL_REVIEW",
                    "issues": [{
                        "code": "UNREADABLE_DOCUMENT",
                        "severity": "WARNING",
                        "message": "Document is unreadable.",
                        "recommendation": (
                            "Upload a clearer version."
                        )
                    }]
                },
                app_id
            )

            return jsonify({
                "success": True,
                "doc_id": doc_id,
                "overall_status": "MANUAL_REVIEW",
                "issues": issues,
                "checks": {},
                "extracted_fields": {},
                "authenticity": "NOT_INDEPENDENTLY_VERIFIED",
                "has_qr": False
            })

        # ── EXTRACT DOCUMENT FIELDS ──────────────────────────────────────

        fields = extract_document_info(
            raw_text,
            expected_type=doc_type
        )

        # Store extracted fields
        execute_db(
            """
            INSERT INTO extracted_document_fields (
                application_document_id,
                raw_ocr_text,
                detected_document_type,
                applicant_name,
                certificate_number,
                issue_date,
                expiry_date,
                validity_status,
                annual_income,
                caste_category,
                institution_name,
                register_number,
                academic_year,
                percentage,
                cgpa,
                sgpa,
                total_marks,
                max_marks,
                pass_status,
                bank_account_no,
                bank_ifsc,
                qr_signature_present,
                qr_data,
                authenticity_status,
                extraction_confidence
            )
            VALUES (
                %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s,
                %s, %s,
                %s, %s,
                'NOT_INDEPENDENTLY_VERIFIED',
                %s
            )
            """,
            (
                doc_id,
                raw_text[:20000],
                fields.get("detected_document_type"),
                fields.get("applicant_name"),
                fields.get("certificate_number"),
                fields.get("issue_date"),
                fields.get("expiry_date"),
                fields.get(
                    "validity_status",
                    "VALIDITY_UNCLEAR"
                ),
                fields.get("annual_income"),
                fields.get("caste_category"),
                fields.get("institution_name"),
                fields.get("register_number"),
                fields.get("academic_year"),
                fields.get("percentage"),
                fields.get("cgpa"),
                fields.get("sgpa"),
                fields.get("total_marks"),
                fields.get("max_marks"),
                fields.get("pass_status"),
                fields.get("bank_account_no"),
                fields.get("bank_ifsc"),
                1 if has_qr else 0,
                qr_data or None,
                round(ocr_confidence, 2)
            )
        )

        # ── SCHOLARSHIP-SPECIFIC RULES ───────────────────────────────────

        rules = query_db(
            """
            SELECT *
            FROM eligibility_rules
            WHERE scholarship_id = %s
            """,
            (app["scholarship_id"],),
            one=True
        ) or {}

        # ── CROSS-DOCUMENT CONSISTENCY ───────────────────────────────────

        other_docs = query_db(
            """
            SELECT edf.*
            FROM extracted_document_fields edf
            JOIN application_documents ad
                ON edf.application_document_id = ad.id
            WHERE ad.application_id = %s
              AND ad.id != %s
              AND ad.verification_status = 'VERIFIED'
            """,
            (app_id, doc_id)
        )

        verification = verify_document_against_profile(
            extracted_fields=fields,
            student_profile=student,
            scholarship_rules=rules,
            expected_doc_type=doc_type,
            other_verified_docs=other_docs
        )

        overall_status = verification["overall_status"]
        checks = verification["checks"]
        issues = verification["issues"]

        # ── MAP TO DATABASE STATUS ───────────────────────────────────────

        db_status_map = {
            "VERIFIED": "VERIFIED",
            "MANUAL_REVIEW": "MANUAL_REVIEW",
            "REJECTED": "REJECTED"
        }

        db_ver_status = db_status_map.get(
            overall_status,
            "REJECTED"
        )

        execute_db(
            """
            UPDATE application_documents
            SET ocr_status = 'COMPLETE',
                verification_status = %s
            WHERE id = %s
            """,
            (db_ver_status, doc_id)
        )

        # ── STORE VERIFICATION RESULT ────────────────────────────────────

        execute_db(
            """
            INSERT INTO verification_results (
                application_document_id,
                overall_status,
                doc_type_match,
                name_match_score,
                name_match_passed,
                dob_match_passed,
                register_no_match_passed,
                institution_match_passed,
                academic_year_match_passed,
                income_criteria_passed,
                marks_criteria_passed,
                validity_check_passed,
                issues_json,
                checks_summary_json
            )
            VALUES (
                %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s,
                %s, %s
            )
            """,
            (
                doc_id,
                overall_status,
                1 if checks.get("doc_type_match", True) else 0,
                checks.get("name_match_score", 0.0),
                1 if checks.get("name_match_passed", True) else 0,
                1 if checks.get("dob_match_passed", True) else 0,
                1 if checks.get("register_no_match_passed", True) else 0,
                1 if checks.get("institution_match_passed", True) else 0,
                1 if checks.get("academic_year_match_passed", True) else 0,
                1 if checks.get("income_criteria_passed", True) else 0,
                1 if checks.get("marks_criteria_passed", True) else 0,
                1 if checks.get("validity_check_passed", True) else 0,
                json.dumps(issues),
                json.dumps(checks)
            )
        )

        # ── CREATE MANUAL REVIEW RECORD ──────────────────────────────────

        if overall_status == "MANUAL_REVIEW":

            warning_msgs = " | ".join(
                i["message"]
                for i in issues
                if i.get("severity") == "WARNING"
            )

            execute_db(
                """
                INSERT INTO manual_reviews (
                    application_document_id,
                    status,
                    reason_for_review
                )
                VALUES (%s, 'PENDING', %s)
                """,
                (
                    doc_id,
                    warning_msgs or "Flagged for administrative review"
                )
            )

        # ── SEND NOTIFICATION ────────────────────────────────────────────

        trigger_verification_notifications(
            session["user_id"],
            doc_type,
            verification,
            app_id
        )

        log_audit(
            "DOCUMENT_VERIFIED",
            "application_documents",
            doc_id,
            {
                "overall_status": overall_status,
                "doc_type": doc_type
            }
        )

        # ── BUILD USER-FRIENDLY EXTRACTED SUMMARY ────────────────────────

        extracted_summary = {}

        if fields.get("applicant_name"):
            extracted_summary["Applicant Name"] = (
                fields["applicant_name"]
            )

        if fields.get("annual_income") is not None:
            extracted_summary["Annual Income"] = (
                f"₹{fields['annual_income']:,.0f}"
            )

        if fields.get("percentage") is not None:
            extracted_summary["Percentage"] = (
                f"{fields['percentage']}%"
            )

        if fields.get("cgpa") is not None:
            extracted_summary["CGPA"] = str(fields["cgpa"])

        if fields.get("sgpa") is not None:
            extracted_summary["SGPA"] = str(fields["sgpa"])

        if fields.get("register_number"):
            extracted_summary["Register No."] = (
                fields["register_number"]
            )

        if fields.get("academic_year"):
            extracted_summary["Academic Year"] = (
                fields["academic_year"]
            )

        if fields.get("institution_name"):
            extracted_summary["Institution"] = (
                fields["institution_name"]
            )

        if fields.get("validity_status"):
            extracted_summary["Validity"] = (
                fields["validity_status"].replace("_", " ")
            )

        if fields.get("aadhaar_last_four"):
            extracted_summary["Aadhaar Number"] = f"XXXX-XXXX-{fields['aadhaar_last_four']}"

        if has_qr:
            extracted_summary["QR Code"] = (
                "Detected (Not Independently Verified)"
            )

        return jsonify({
            "success": True,
            "doc_id": doc_id,
            "overall_status": overall_status,
            "issues": issues,
            "checks": checks,
            "extracted_fields": extracted_summary,
            "authenticity": "NOT_INDEPENDENTLY_VERIFIED",
            "has_qr": has_qr,
            "ocr_confidence": round(ocr_confidence, 1)
        })

    except Exception as e:

        # OCR engine error
        execute_db(
            """
            UPDATE application_documents
            SET ocr_status = 'ERROR',
                verification_status = 'MANUAL_REVIEW'
            WHERE id = %s
            """,
            (doc_id,)
        )

        log_audit(
            "DOCUMENT_OCR_ERROR",
            "application_documents",
            doc_id,
            {"error": str(e)}
        )

        return jsonify({
            "success": True,
            "doc_id": doc_id,
            "overall_status": "MANUAL_REVIEW",
            "issues": [{
                "code": "OCR_ERROR",
                "severity": "WARNING",
                "message": (
                    "Automated verification encountered an issue. "
                    "Sent for manual review."
                ),
                "recommendation": (
                    "An administrator will review your document."
                )
            }],
            "checks": {},
            "extracted_fields": {},
            "authenticity": "NOT_INDEPENDENTLY_VERIFIED",
            "has_qr": False
        })


# ─────────────────────────────────────────────────────────────────────────────
# FINAL SUBMISSION
# ─────────────────────────────────────────────────────────────────────────────

@student_bp.route(
    "/submit/<int:app_id>",
    methods=["POST"]
)
@student_required
def submit_application(app_id):

    validate_csrf()

    student = get_current_student_profile()

    app = query_db(
        """
        SELECT
            a.*,
            s.name as scholarship_name,
            s.application_mode,
            s.official_url,
            s.closing_date,
            s.id as sch_id
        FROM applications a
        JOIN scholarships s
            ON a.scholarship_id = s.id
        WHERE a.id = %s
          AND a.student_profile_id = %s
        """,
        (app_id, student["id"]),
        one=True
    )

    if not app:
        flash("Application not found.", "danger")
        return redirect(url_for("student.dashboard"))

    if app["status"] == "SUBMITTED":

        flash(
            "This application has already been submitted.",
            "info"
        )

        return redirect(
            url_for(
                "student.application_status",
                app_id=app_id
            )
        )

    # Check closing date again before final submission
    closing_date = normalize_date(app.get("closing_date"))

    if closing_date and closing_date < date.today():

        flash(
            "The application deadline has passed. "
            "This application cannot be submitted.",
            "danger"
        )

        return redirect(
            url_for(
                "student.apply",
                scholarship_id=app["sch_id"]
            )
        )

    # ── VERIFY ALL MANDATORY DOCUMENTS ───────────────────────────────────

    checklist = get_dynamic_document_checklist(
        app["sch_id"],
        student
    )

    mandatory_types = {
        item["document_type"]
        for item in checklist
        if item["is_mandatory"]
    }

    blocking_issues = []

    for doc_type in mandatory_types:

        doc = query_db(
            """
            SELECT ad.verification_status
            FROM application_documents ad
            WHERE ad.application_id = %s
              AND ad.document_type = %s
            ORDER BY ad.upload_version DESC
            LIMIT 1
            """,
            (app_id, doc_type),
            one=True
        )

        if not doc:

            blocking_issues.append(
                f"Missing: {doc_type.replace('_', ' ').title()}"
            )

        elif doc["verification_status"] == "REJECTED":

            blocking_issues.append(
                f"Verification failed: "
                f"{doc_type.replace('_', ' ').title()}"
            )

        elif doc["verification_status"] in (
            "PENDING",
            "UNVERIFIED",
            "PROCESSING"
        ):

            blocking_issues.append(
                f"Verification pending: "
                f"{doc_type.replace('_', ' ').title()}"
            )

        elif doc["verification_status"] == "MANUAL_REVIEW":

            blocking_issues.append(
                f"Manual review pending: "
                f"{doc_type.replace('_', ' ').title()}"
            )

    if blocking_issues:

        flash(
            "Cannot submit — resolve all document issues first: "
            + "; ".join(blocking_issues),
            "danger"
        )

        return redirect(
            url_for(
                "student.apply",
                scholarship_id=app["sch_id"]
            )
        )

    # ── MARK APPLICATION AS SUBMITTED ────────────────────────────────────

    execute_db(
        """
        UPDATE applications
        SET status = 'SUBMITTED',
            submission_date = CURRENT_TIMESTAMP
        WHERE id = %s
        """,
        (app_id,)
    )

    log_audit(
        "APPLICATION_SUBMITTED",
        "applications",
        app_id,
        {
            "scholarship": app["scholarship_name"]
        }
    )

    create_notification(
        user_id=session["user_id"],
        title="Application Submitted Successfully",
        message=(
            f"Your application for '{app['scholarship_name']}' "
            "has been submitted. Keep your documents safe."
        ),
        notif_type="APPLICATION_SUBMITTED",
        action_url=f"/student/application/{app_id}"
    )

    # ── EXTERNAL PORTAL REDIRECT ─────────────────────────────────────────

    if app["application_mode"] == "EXTERNAL_PORTAL":

        flash(
            "All documents verified! Now apply on the official portal.",
            "success"
        )

        return render_template(
            "student/external_redirect.html",
            app=app,
            scholarship_name=app["scholarship_name"],
            official_url=app["official_url"]
        )

    flash(
        f"Application submitted successfully! "
        f"Reference: {app['application_number']}",
        "success"
    )

    return redirect(
        url_for(
            "student.application_status",
            app_id=app_id
        )
    )


# ─────────────────────────────────────────────────────────────────────────────
# APPLICATION STATUS
# ─────────────────────────────────────────────────────────────────────────────

@student_bp.route("/application/<int:app_id>")
@student_required
def application_status(app_id):

    student = get_current_student_profile()

    app = query_db(
        """
        SELECT
            a.*,
            s.name as scholarship_name,
            s.provider,
            s.official_url,
            s.scholarship_amount,
            s.application_mode,
            s.closing_date
        FROM applications a
        JOIN scholarships s
            ON a.scholarship_id = s.id
        WHERE a.id = %s
          AND a.student_profile_id = %s
        """,
        (app_id, student["id"]),
        one=True
    )

    if not app:

        flash("Application not found.", "danger")

        return redirect(
            url_for("student.dashboard")
        )

    docs = query_db(
        """
        SELECT
            ad.*,
            vr.overall_status as ver_status,
            vr.issues_json,
            vr.checks_summary_json,
            edf.applicant_name,
            edf.validity_status,
            edf.percentage,
            edf.cgpa,
            edf.annual_income,
            edf.register_number,
            edf.academic_year
        FROM application_documents ad
        LEFT JOIN verification_results vr
            ON vr.application_document_id = ad.id
        LEFT JOIN extracted_document_fields edf
            ON edf.application_document_id = ad.id
        WHERE ad.application_id = %s
        ORDER BY ad.document_type, ad.upload_version DESC
        """,
        (app_id,)
    )

    return render_template(
        "student/application_status.html",
        app=app,
        docs=docs,
        student=student
    )


# ─────────────────────────────────────────────────────────────────────────────
# NOTIFICATIONS
# ─────────────────────────────────────────────────────────────────────────────

@student_bp.route("/notifications")
@student_required
def notifications():

    user_id = session["user_id"]

    notifs = query_db(
        """
        SELECT *
        FROM notifications
        WHERE user_id = %s
        ORDER BY created_at DESC
        LIMIT 50
        """,
        (user_id,)
    )

    # Mark all as read
    execute_db(
        """
        UPDATE notifications
        SET is_read = 1
        WHERE user_id = %s AND is_read = 0
        """,
        (user_id,)
    )

    return render_template(
        "student/notifications.html",
        notifications=notifs
    )


@student_bp.route("/notifications/count")
@student_required
def notification_count():

    user_id = session["user_id"]

    cnt = query_db(
        """
        SELECT count(*) as c
        FROM notifications
        WHERE user_id = %s AND is_read = 0
        """,
        (user_id,),
        one=True
    )

    return jsonify({
        "count": cnt["c"] if cnt else 0
    })
