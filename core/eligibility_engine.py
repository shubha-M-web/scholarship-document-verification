
"""
Scholarship Eligibility Matching and Dynamic Document Checklist Engine.

Compares student profile and academic performance against:
- Education levels (Class 1-10, PUC, Diploma, Degree, PG, PhD)
- Category and caste restrictions
- State and domicile restrictions
- Annual family income ceilings
- Percentage and CGPA thresholds
- Gender and PwD/Minority reservations

Important:
Percentage and CGPA are never automatically converted into each other.
Unsupported grading systems require manual review.
"""

import json
from database import query_db


def evaluate_student_eligibility(
    student_profile: dict,
    scholarship_id: int = None
) -> list[dict] | dict:
    """
    Evaluates eligibility for one scholarship or all active scholarships.

    Returns:
    - match_status: ELIGIBLE, POTENTIAL_MATCH, or INELIGIBLE
    - match_score: 0 to 100
    - criteria_breakdown: detailed status of each condition
    - failure_reasons: human-readable explanations
    - missing_info: information needed to confirm eligibility
    """

    if scholarship_id:
        scholarships = query_db("""
            SELECT s.*, er.min_percentage, er.min_cgpa,
                   er.max_annual_income,
                   er.allowed_education_levels,
                   er.allowed_categories,
                   er.allowed_states,
                   er.allowed_gender,
                   er.allowed_courses_branches,
                   er.requires_pwd,
                   er.requires_minority,
                   src.name AS source_name,
                   src.source_type
            FROM scholarships s
            JOIN eligibility_rules er
                ON s.id = er.scholarship_id
            LEFT JOIN scholarship_sources src
                ON s.source_id = src.id
            WHERE s.id = %s AND s.is_active = 1
        """, (scholarship_id,))
    else:
        scholarships = query_db("""
            SELECT s.*, er.min_percentage, er.min_cgpa,
                   er.max_annual_income,
                   er.allowed_education_levels,
                   er.allowed_categories,
                   er.allowed_states,
                   er.allowed_gender,
                   er.allowed_courses_branches,
                   er.requires_pwd,
                   er.requires_minority,
                   src.name AS source_name,
                   src.source_type
            FROM scholarships s
            JOIN eligibility_rules er
                ON s.id = er.scholarship_id
            LEFT JOIN scholarship_sources src
                ON s.source_id = src.id
            WHERE s.is_active = 1
            ORDER BY s.closing_date ASC
        """)

    results = []

    edu = student_profile.get("education") or {}

    student_income = student_profile.get("annual_family_income")
    student_cat = student_profile.get("category")
    student_state = student_profile.get("state")
    student_gender = student_profile.get("gender")

    student_pwd = bool(student_profile.get("is_pwd"))
    student_minority = bool(student_profile.get("is_minority"))

    student_edu_level = edu.get("education_level")
    student_score_type = edu.get("grading_type")

    try:
        student_score_val = float(edu.get("score_value") or 0.0)
    except (TypeError, ValueError):
        student_score_val = 0.0

    for s in scholarships:

        breakdown = {}
        failures = []
        missing_info = []
        is_potential = False

        # -------------------------------------------------
        # Parse eligibility rule lists safely
        # -------------------------------------------------

        try:
            allowed_levels = json.loads(
                s.get("allowed_education_levels") or "[]"
            )
        except (ValueError, TypeError):
            allowed_levels = []

        try:
            allowed_cats = json.loads(
                s.get("allowed_categories") or "[]"
            )
        except (ValueError, TypeError):
            allowed_cats = []

        try:
            allowed_states = json.loads(
                s.get("allowed_states") or "[]"
            )
        except (ValueError, TypeError):
            allowed_states = []

        # -------------------------------------------------
        # 1. Education Level Check
        # -------------------------------------------------

        if not student_edu_level:

            missing_info.append("Education Level")
            is_potential = True

            breakdown["education_level"] = {
                "passed": None,
                "note": "Education details not completed"
            }

        elif (
            "ALL" in allowed_levels
            or student_edu_level in allowed_levels
        ):

            breakdown["education_level"] = {
                "passed": True,
                "note": f"Matches {student_edu_level}"
            }

        else:

            breakdown["education_level"] = {
                "passed": False,
                "note": (
                    f"Requires {', '.join(allowed_levels)} "
                    f"(Student is {student_edu_level})"
                )
            }

            failures.append(
                f"Education level requires {', '.join(allowed_levels)}"
            )

        # -------------------------------------------------
        # 2. Category Check
        # -------------------------------------------------

        if not student_cat:

            missing_info.append("Social Category")
            is_potential = True

            breakdown["category"] = {
                "passed": None,
                "note": "Category not specified"
            }

        elif (
            "ALL" in allowed_cats
            or student_cat in allowed_cats
        ):

            breakdown["category"] = {
                "passed": True,
                "note": f"Matches {student_cat}"
            }

        else:

            breakdown["category"] = {
                "passed": False,
                "note": f"Restricted to {', '.join(allowed_cats)}"
            }

            failures.append(
                f"Category restricted to {', '.join(allowed_cats)}"
            )

        # -------------------------------------------------
        # 3. State / Domicile Check
        # -------------------------------------------------

        if not student_state:

            missing_info.append("State of Domicile")
            is_potential = True

            breakdown["state"] = {
                "passed": None,
                "note": "State not specified"
            }

        elif (
            "ALL" in allowed_states
            or student_state in allowed_states
        ):

            breakdown["state"] = {
                "passed": True,
                "note": f"Eligible in {student_state}"
            }

        else:

            breakdown["state"] = {
                "passed": False,
                "note": (
                    "Restricted to domicile in "
                    + ", ".join(allowed_states)
                )
            }

            failures.append(
                "Only available for residents of "
                + ", ".join(allowed_states)
            )

        # -------------------------------------------------
        # 4. Annual Family Income Check
        # -------------------------------------------------

        max_inc = s.get("max_annual_income")

        if max_inc is not None:

            if student_income is None:

                missing_info.append("Annual Family Income")
                is_potential = True

                breakdown["income"] = {
                    "passed": None,
                    "note": "Income details not provided"
                }

            else:

                try:
                    income_value = float(student_income)
                    income_limit = float(max_inc)

                    if income_value <= income_limit:

                        breakdown["income"] = {
                            "passed": True,
                            "note": (
                                f"Income INR {income_value:,.0f} "
                                f"is within ceiling INR {income_limit:,.0f}"
                            )
                        }

                    else:

                        breakdown["income"] = {
                            "passed": False,
                            "note": (
                                f"Income INR {income_value:,.0f} "
                                f"exceeds limit INR {income_limit:,.0f}"
                            )
                        }

                        failures.append(
                            "Annual family income exceeds ceiling of "
                            f"INR {income_limit:,.0f}"
                        )

                except (TypeError, ValueError):

                    missing_info.append("Valid Annual Family Income")
                    is_potential = True

                    breakdown["income"] = {
                        "passed": None,
                        "note": "Income value could not be verified"
                    }

        else:

            breakdown["income"] = {
                "passed": True,
                "note": "No family income ceiling"
            }

        # -------------------------------------------------
        # 5. Academic Marks / Score Check
        # -------------------------------------------------

        try:
            min_pct = float(s.get("min_percentage") or 0.0)
        except (TypeError, ValueError):
            min_pct = 0.0

        try:
            min_cgpa = float(s.get("min_cgpa") or 0.0)
        except (TypeError, ValueError):
            min_cgpa = 0.0

        if min_pct > 0 or min_cgpa > 0:

            if student_score_val <= 0:

                missing_info.append("Academic Marks / CGPA")
                is_potential = True

                breakdown["academic_score"] = {
                    "passed": None,
                    "note": "Academic marks or grade not provided"
                }

            else:

                score_type = (
                    (student_score_type or "")
                    .strip()
                    .upper()
                )

                # Percentage is compared only with percentage rules.
                if score_type in ["PERCENTAGE", "PERCENT"]:

                    if min_pct > 0:

                        if student_score_val >= min_pct:

                            breakdown["academic_score"] = {
                                "passed": True,
                                "note": (
                                    f"Percentage {student_score_val}% "
                                    f"meets minimum {min_pct}%"
                                )
                            }

                        else:

                            breakdown["academic_score"] = {
                                "passed": False,
                                "note": (
                                    f"Percentage {student_score_val}% "
                                    f"is below required {min_pct}%"
                                )
                            }

                            failures.append(
                                f"Requires minimum percentage of {min_pct}%"
                            )

                    else:

                        is_potential = True

                        missing_info.append(
                            "Official CGPA conversion formula"
                        )

                        breakdown["academic_score"] = {
                            "passed": None,
                            "note": (
                                "Scholarship requires CGPA. "
                                "Percentage cannot be converted without "
                                "the institution's official formula."
                            )
                        }

                # CGPA is compared only with CGPA rules.
                elif score_type == "CGPA":

                    if min_cgpa > 0:

                        if student_score_val >= min_cgpa:

                            breakdown["academic_score"] = {
                                "passed": True,
                                "note": (
                                    f"CGPA {student_score_val} "
                                    f"meets minimum {min_cgpa}"
                                )
                            }

                        else:

                            breakdown["academic_score"] = {
                                "passed": False,
                                "note": (
                                    f"CGPA {student_score_val} "
                                    f"is below required {min_cgpa}"
                                )
                            }

                            failures.append(
                                f"Requires minimum CGPA of {min_cgpa}"
                            )

                    else:

                        is_potential = True

                        missing_info.append(
                            "Official percentage conversion formula"
                        )

                        breakdown["academic_score"] = {
                            "passed": None,
                            "note": (
                                "Scholarship requires percentage. "
                                "CGPA cannot be converted without "
                                "the institution's official formula."
                            )
                        }

                # SGPA, GPA and grades need compatible criteria.
                else:

                    is_potential = True

                    missing_info.append(
                        "Official grading equivalence or manual academic review"
                    )

                    breakdown["academic_score"] = {
                        "passed": None,
                        "note": (
                            f"Student uses {score_type or 'an unspecified grading system'}. "
                            "Automatic comparison is not supported. "
                            "Manual review is required."
                        )
                    }

        else:

            breakdown["academic_score"] = {
                "passed": True,
                "note": "No minimum marks barrier"
            }

        # -------------------------------------------------
        # 6. Gender Check
        # -------------------------------------------------

        req_gender = s.get("allowed_gender") or "ALL"

        if req_gender != "ALL":

            if not student_gender:

                missing_info.append("Gender")
                is_potential = True

                breakdown["gender"] = {
                    "passed": None,
                    "note": "Gender details not provided"
                }

            elif student_gender.lower() == req_gender.lower():

                breakdown["gender"] = {
                    "passed": True,
                    "note": f"Eligible gender ({req_gender})"
                }

            else:

                breakdown["gender"] = {
                    "passed": False,
                    "note": (
                        f"Only eligible for {req_gender} candidates"
                    )
                }

                failures.append(
                    f"Restricted to {req_gender} applicants"
                )

        else:

            breakdown["gender"] = {
                "passed": True,
                "note": "Open to all genders"
            }

        # -------------------------------------------------
        # 7. Special Reservations: PwD / Minority
        # -------------------------------------------------

        if s.get("requires_pwd") and not student_pwd:

            breakdown["pwd"] = {
                "passed": False,
                "note": (
                    "Reserved for Persons with Disabilities (PwD)"
                )
            }

            failures.append(
                "Reserved for Persons with Disabilities (PwD)"
            )

        else:

            breakdown["pwd"] = {
                "passed": True,
                "note": (
                    "PwD condition satisfied"
                    if student_pwd
                    else "No PwD restriction"
                )
            }

        if s.get("requires_minority") and not student_minority:

            breakdown["minority"] = {
                "passed": False,
                "note": "Reserved for Minority communities"
            }

            failures.append(
                "Reserved for notified minority communities"
            )

        else:

            breakdown["minority"] = {
                "passed": True,
                "note": (
                    "Minority condition satisfied"
                    if student_minority
                    else "No minority restriction"
                )
            }

        # -------------------------------------------------
        # 8. Final Eligibility Status
        # -------------------------------------------------

        if failures:

            match_status = "INELIGIBLE"
            match_score = max(
                10,
                100 - (len(failures) * 30)
            )

        elif is_potential:

            match_status = "POTENTIAL_MATCH"
            match_score = 70

        else:

            match_status = "ELIGIBLE"
            match_score = 100

        item = {
            "scholarship": s,
            "match_status": match_status,
            "match_score": match_score,
            "criteria_breakdown": breakdown,
            "failure_reasons": failures,
            "missing_info": missing_info
        }

        results.append(item)

    if scholarship_id:
        return results[0] if results else None

    return results


def get_dynamic_document_checklist(
    scholarship_id: int,
    student_profile: dict
) -> list[dict]:
    """
    Fetches the document requirements for the selected scholarship
    and filters them according to the student's category,
    disability and minority status.
    """

    raw_reqs = query_db("""
        SELECT *
        FROM scholarship_document_requirements
        WHERE scholarship_id = %s
        ORDER BY is_mandatory DESC, id ASC
    """, (scholarship_id,))

    checklist = []

    student_cat = (
        student_profile.get("category") or ""
    ).upper()

    is_pwd = bool(student_profile.get("is_pwd"))
    is_minority = bool(student_profile.get("is_minority"))

    for req in raw_reqs:

        rule = req.get("condition_rule") or "ALWAYS"

        applicable = True

        condition_reason = (
            "Mandatory for all applicants"
            if req["is_mandatory"]
            else "Optional"
        )

        if rule == "IF_CATEGORY_NOT_GENERAL":

            if student_cat in ["GENERAL", "OPEN", ""]:
                applicable = False

            else:
                applicable = True
                condition_reason = (
                    f"Required for {student_cat} category applicants"
                )

        elif rule == "IF_PWD":

            if not is_pwd:
                applicable = False

            else:
                applicable = True
                condition_reason = (
                    "Required for PwD candidate verification"
                )

        elif rule == "IF_MINORITY":

            if not is_minority:
                applicable = False

            else:
                applicable = True
                condition_reason = (
                    "Required for minority community verification"
                )

        if applicable:

            req["condition_reason"] = condition_reason
            checklist.append(req)

    return checklist
