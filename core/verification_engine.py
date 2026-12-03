"""
Real-Time Document Verification Engine.
Performs:
- Fuzzy and token-based name matching (handling initials, honorifics, Indian name variations)
- Document type validation
- Validity and expiration inspection
- Register number and USN cross-check
- Academic year verification
- Scholarship-specific criteria evaluation (income ceilings, minimum marks)
- Cross-document applicant identity consistency
- Intelligent triaging: VERIFIED, REJECTED, or MANUAL_REVIEW
"""
import re
from difflib import SequenceMatcher
from datetime import date
from config import Config

def normalize_name(name: str) -> str:
    """Normalize names: remove titles, punctuation, excess whitespace, and lowercase."""
    if not name:
        return ""
    # Remove titles & honorifics
    cleaned = re.sub(r'\b(mr|mrs|ms|miss|kumari|shri|smt|dr|master)\b\.?', '', name, flags=re.IGNORECASE)
    # Remove non-alphabet characters
    cleaned = re.sub(r'[^a-zA-Z\s]', ' ', cleaned)
    # Normalize spaces
    tokens = [t.strip().lower() for t in cleaned.split() if len(t.strip()) > 0]
    return " ".join(tokens)

def compute_name_similarity(name1: str, name2: str) -> float:
    """
    Calculate similarity score (0 to 100) between two names.
    Combines Levenshtein ratio with token-based set matching for initials.
    """
    n1 = normalize_name(name1)
    n2 = normalize_name(name2)

    if not n1 or not n2:
        return 0.0

    if n1 == n2:
        return 100.0

    tokens1 = set(n1.split())
    tokens2 = set(n2.split())

    # Exact token intersection
    intersection = tokens1.intersection(tokens2)
    union = tokens1.union(tokens2)
    jaccard = (len(intersection) / len(union)) * 100.0

    # Sequence matcher ratio
    seq_ratio = SequenceMatcher(None, n1, n2).ratio() * 100.0

    # Initial matching heuristic (e.g. "Rahul S" vs "Rahul Sharma")
    initial_match = False
    for t1 in tokens1:
        for t2 in tokens2:
            if len(t1) == 1 and t2.startswith(t1):
                initial_match = True
            elif len(t2) == 1 and t1.startswith(t2):
                initial_match = True

    score = max(seq_ratio, jaccard)
    if initial_match and score < 75.0 and len(intersection) >= 1:
        score = min(100.0, score + 25.0)

    return round(score, 2)

def normalize_code(val: str) -> str:
    """Remove spaces, hyphens, and slashes for register/cert numbers."""
    if not val:
        return ""
    return re.sub(r'[\s\-_/]', '', str(val)).upper()

def verify_document_against_profile(
    extracted_fields: dict,
    student_profile: dict,
    scholarship_rules: dict,
    expected_doc_type: str,
    other_verified_docs: list = None
) -> dict:
    """
    Full real-time verification suite.
    Returns:
    - overall_status: 'VERIFIED', 'REJECTED', or 'MANUAL_REVIEW'
    - issues: list of issue objects
    - checks: dict of specific check results
    """
    issues = []
    checks = {
        "doc_type_match": True,
        "name_match_score": 0.0,
        "name_match_passed": True,
        "dob_match_passed": True,
        "register_no_match_passed": True,
        "institution_match_passed": True,
        "academic_year_match_passed": True,
        "income_criteria_passed": True,
        "marks_criteria_passed": True,
        "validity_check_passed": True
    }

    detected_type = extracted_fields.get("detected_document_type")
    
    # 1. Document Type Check
    if detected_type and detected_type != "UNKNOWN" and expected_doc_type:
        # Check compatible mappings
        compatible = False
        if detected_type == expected_doc_type:
            compatible = True
        elif expected_doc_type in ["MARKS_CARD", "GRADE_SHEET"] and detected_type in ["MARKS_CARD", "GRADE_SHEET"]:
            compatible = True
        elif expected_doc_type in ["CASTE_CERT", "EWS_CERT"] and detected_type in ["CASTE_CERT", "EWS_CERT"]:
            compatible = True
        elif expected_doc_type in ["BONAFIDE_CERT", "STUDY_CERT"] and detected_type in ["BONAFIDE_CERT", "STUDY_CERT", "COLLEGE_ADMISSION"]:
            compatible = True
        elif expected_doc_type in ["AADHAAR_CARD", "IDENTITY_PROOF"] and detected_type in ["AADHAAR_CARD", "IDENTITY_PROOF"]:
            compatible = True
        elif expected_doc_type in ["COLLEGE_ADMISSION", "ADMISSION_RECEIPT"] and detected_type in ["COLLEGE_ADMISSION", "ADMISSION_RECEIPT", "BONAFIDE_CERT", "STUDY_CERT"]:
            compatible = True

        if not compatible:
            checks["doc_type_match"] = False
            issues.append({
                "code": "WRONG_DOC_TYPE",
                "severity": "ERROR",
                "field": "document_type",
                "message": f"Wrong document uploaded. System detected '{detected_type}' instead of required '{expected_doc_type}'.",
                "recommendation": f"Please upload the correct {expected_doc_type.replace('_', ' ').title()} document."
            })

    # 2. Name Matching
    extracted_name = extracted_fields.get("applicant_name")
    student_name = student_profile.get("full_name")
    
    if extracted_name and student_name:
        sim = compute_name_similarity(extracted_name, student_name)
        checks["name_match_score"] = sim
        if sim >= Config.NAME_MATCH_THRESHOLD:
            checks["name_match_passed"] = True
        elif sim >= 50.0:
            checks["name_match_passed"] = True  # Borderline -> send to manual review rather than hard reject
            issues.append({
                "code": "NAME_VARIATION_REVIEW",
                "severity": "WARNING",
                "field": "applicant_name",
                "message": f"Name variation detected: Document shows '{extracted_name}', profile shows '{student_name}' (similarity {sim}%).",
                "recommendation": "Queued for admin manual review. If this is due to initials or family name spelling, it will be validated."
            })
        else:
            checks["name_match_passed"] = False
            issues.append({
                "code": "NAME_MISMATCH",
                "severity": "ERROR",
                "field": "applicant_name",
                "message": f"Name mismatch: Document shows '{extracted_name}', but your registered profile name is '{student_name}'.",
                "recommendation": "Ensure the document belongs to you. If there is a legal name difference, update your profile or provide affidavit."
            })

    # 3. Validity and Expiry Check
    validity_status = extracted_fields.get("validity_status")
    exp_date = extracted_fields.get("expiry_date")
    
    if validity_status == "EXPIRED":
        checks["validity_check_passed"] = False
        exp_str = exp_date.strftime("%d-%m-%Y") if exp_date else "the past"
        issues.append({
            "code": "CERTIFICATE_EXPIRED",
            "severity": "ERROR",
            "field": "expiry_date",
            "message": f"Certificate has expired on {exp_str}.",
            "recommendation": "Please upload a newly issued, valid certificate from the appropriate issuing authority."
        })
    elif validity_status == "EXPIRING_SOON":
        exp_str = exp_date.strftime("%d-%m-%Y") if exp_date else "soon"
        issues.append({
            "code": "EXPIRING_SOON",
            "severity": "WARNING",
            "field": "expiry_date",
            "message": f"Certificate will expire soon on {exp_str}.",
            "recommendation": "Accepted for now, but renewal is recommended before scholarship disbursement."
        })
    elif validity_status == "MANUAL_REVIEW_REQUIRED":
        issues.append({
            "code": "VALIDITY_UNCLEAR",
            "severity": "WARNING",
            "field": "validity_status",
            "message": "Certificate issue date is older than 1 year; validity duration requires official administrative verification.",
            "recommendation": "Routed to scholarship administrator for verification."
        })

    # 4. Register Number / USN Matching (Marks Card, Bonafide, Admission)
    edu = student_profile.get("education") or {}
    expected_reg_no = edu.get("register_number")
    extracted_reg_no = extracted_fields.get("register_number")
    
    if expected_doc_type in ["MARKS_CARD", "BONAFIDE_CERT", "COLLEGE_ADMISSION"] and expected_reg_no and extracted_reg_no:
        if normalize_code(expected_reg_no) != normalize_code(extracted_reg_no):
            checks["register_no_match_passed"] = False
            issues.append({
                "code": "REGISTER_NO_MISMATCH",
                "severity": "ERROR",
                "field": "register_number",
                "message": f"Register/USN number mismatch: Document shows '{extracted_reg_no}', but profile records '{expected_reg_no}'.",
                "recommendation": "Upload the document corresponding to your registered USN/Roll Number."
            })

    # 4b. Aadhaar Last-4 Verification (Aadhaar Card)
    expected_aadhaar = student_profile.get("aadhaar_last_four")
    extracted_aadhaar = extracted_fields.get("aadhaar_last_four")
    if expected_doc_type in ["AADHAAR_CARD", "IDENTITY_PROOF"] and expected_aadhaar and extracted_aadhaar:
        if expected_aadhaar != extracted_aadhaar:
            checks["aadhaar_match_passed"] = False
            issues.append({
                "code": "AADHAAR_MISMATCH",
                "severity": "ERROR",
                "field": "aadhaar_last_four",
                "message": f"Aadhaar last 4 digits mismatch: Document shows '{extracted_aadhaar}', profile records '{expected_aadhaar}'.",
                "recommendation": "Upload your own valid Aadhaar card with matching details."
            })
        else:
            checks["aadhaar_match_passed"] = True

    # 5. Academic Year Matching (Marks Card, Bonafide, Admission)
    expected_acad_year = edu.get("academic_year")
    extracted_acad_year = extracted_fields.get("academic_year")
    if expected_acad_year and extracted_acad_year and expected_doc_type in ["MARKS_CARD", "BONAFIDE_CERT", "COLLEGE_ADMISSION"]:
        n_exp = re.sub(r'[^0-9]', '', expected_acad_year)
        n_ext = re.sub(r'[^0-9]', '', extracted_acad_year)
        if n_exp and n_ext and n_exp not in n_ext and n_ext not in n_exp:
            checks["academic_year_match_passed"] = False
            issues.append({
                "code": "ACADEMIC_YEAR_MISMATCH",
                "severity": "ERROR",
                "field": "academic_year",
                "message": f"Academic year mismatch: Document indicates '{extracted_acad_year}', expected '{expected_acad_year}'.",
                "recommendation": "Upload document for the currently active academic year."
            })

    # 6. Scholarship Specific Conditions
    # Income Check
    max_income = scholarship_rules.get("max_annual_income")
    extracted_income = extracted_fields.get("annual_income")
    if max_income is not None and extracted_income is not None:
        if float(extracted_income) > float(max_income):
            checks["income_criteria_passed"] = False
            issues.append({
                "code": "INCOME_LIMIT_EXCEEDED",
                "severity": "ERROR",
                "field": "annual_income",
                "message": f"Income on certificate (₹{extracted_income:,.0f}) exceeds the scholarship ceiling (₹{max_income:,.0f}).",
                "recommendation": "You do not meet the income criteria for this specific scholarship."
            })

    # Marks / Percentage / CGPA Check
    min_pct = scholarship_rules.get("min_percentage") or 0.0
    min_cgpa = scholarship_rules.get("min_cgpa") or 0.0
    ext_pct = extracted_fields.get("percentage")
    ext_cgpa = extracted_fields.get("cgpa")
    
    if ext_pct is not None and min_pct > 0:
        if float(ext_pct) < float(min_pct):
            checks["marks_criteria_passed"] = False
            issues.append({
                "code": "MIN_MARKS_NOT_MET",
                "severity": "ERROR",
                "field": "percentage",
                "message": f"Extracted percentage ({ext_pct}%) is below the minimum required ({min_pct}%).",
                "recommendation": "A minimum of {min_pct}% is required for this scholarship."
            })
    if ext_cgpa is not None and min_cgpa > 0:
        if float(ext_cgpa) < float(min_cgpa):
            checks["marks_criteria_passed"] = False
            issues.append({
                "code": "MIN_CGPA_NOT_MET",
                "severity": "ERROR",
                "field": "cgpa",
                "message": f"Extracted CGPA ({ext_cgpa}) is below required minimum ({min_cgpa}).",
                "recommendation": f"A minimum CGPA of {min_cgpa} is required for this scholarship."
            })

    # 7. Cross-Document Consistency Check
    if other_verified_docs and extracted_name:
        for prev_doc in other_verified_docs:
            prev_name = prev_doc.get("applicant_name")
            if prev_name:
                cross_sim = compute_name_similarity(extracted_name, prev_name)
                if cross_sim < 60.0:
                    issues.append({
                        "code": "CROSS_DOC_NAME_INCONSISTENCY",
                        "severity": "WARNING",
                        "field": "applicant_name",
                        "message": f"Name inconsistency across uploaded documents: '{extracted_name}' vs '{prev_name}' on previously verified {prev_doc.get('document_type')}.",
                        "recommendation": "Flagged for manual review to ensure all documents belong to the same applicant."
                    })

    # Determine Overall Verdict
    has_errors = any(i["severity"] == "ERROR" for i in issues)
    has_warnings = any(i["severity"] == "WARNING" for i in issues)

    if has_errors:
        overall_status = "REJECTED"
    elif has_warnings or validity_status in ["MANUAL_REVIEW_REQUIRED", "VALIDITY_UNCLEAR"]:
        overall_status = "MANUAL_REVIEW"
    else:
        overall_status = "VERIFIED"

    return {
        "overall_status": overall_status,
        "issues": issues,
        "checks": checks
    }
