
"""
Document Information Extraction Engine.

Specialized parsers for income, caste/category/EWS, marks cards,
bonafide/study certificates, and bank passbooks.
"""

import re
from datetime import date

from dateutil import parser as date_parser

from config import Config


def parse_date_safe(text: str) -> date | None:
    """Extract and parse the first recognizable date from text."""
    if not text:
        return None

    patterns = [
        r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
        r"\b(\d{4}[/-]\d{1,2}[/-]\d{1,2})\b",
        r"\b(\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[\s,]+\d{4})\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, str(text), re.IGNORECASE)
        if not match:
            continue

        date_text = re.sub(
            r"(\d+)(st|nd|rd|th)",
            r"\1",
            match.group(1),
            flags=re.IGNORECASE
        )

        try:
            return date_parser.parse(date_text, dayfirst=True).date()
        except (ValueError, OverflowError, TypeError):
            continue

    return None


def determine_validity_status(
    issue_date: date | None,
    expiry_date: date | None,
    doc_type: str
) -> tuple[str, date | None]:
    """Evaluate expiry dates and apply conservative certificate-age rules."""

    if doc_type in ("MARKS_CARD", "AADHAAR_CARD", "BANK_PASSBOOK"):
        return "EXPIRY_NOT_APPLICABLE", None

    today = date.today()

    if expiry_date:
        if expiry_date < today:
            return "EXPIRED", expiry_date

        days_left = (expiry_date - today).days

        if days_left <= getattr(Config, "EXPIRING_SOON_DAYS", 30):
            return "EXPIRING_SOON", expiry_date

        return "VALID", expiry_date

    if issue_date:
        years_old = (today - issue_date).days / 365.25

        if doc_type == "INCOME_CERT":
            if years_old > 5:
                return "EXPIRED", None
            if years_old > 1:
                return "MANUAL_REVIEW_REQUIRED", None
            return "VALID", None

        if doc_type == "EWS_CERT":
            return ("EXPIRED", None) if years_old > 1 else ("VALID", None)

        if doc_type == "BONAFIDE_CERT":
            return ("EXPIRED", None) if years_old > 1 else ("VALID", None)

        if doc_type == "CASTE_CERT":
            if years_old > 10:
                return "MANUAL_REVIEW_REQUIRED", None
            return "VALID", None

    return "VALIDITY_UNCLEAR", None


def classify_document_type(
    raw_text: str,
    expected_type: str = None
) -> tuple[str, float]:
    """
    Identify document type using strong document headings and keyword scores.
    Returns (detected_type, confidence).
    """

    text_lower = " ".join((raw_text or "").lower().split())

    scores = {
        "INCOME_CERT": 0,
        "CASTE_CERT": 0,
        "EWS_CERT": 0,
        "MARKS_CARD": 0,
        "BONAFIDE_CERT": 0,
        "DOMICILE_CERT": 0,
        "DISABILITY_CERT": 0,
        "BANK_PASSBOOK": 0,
        "AADHAAR_CARD": 0,
        "COLLEGE_ADMISSION": 0,
    }

    first_part = text_lower[:1500]

    bonafide_titles = [
        "bonafide certificate",
        "bonafide student certificate",
        "study certificate",
        "certificate of study",
        "conduct certificate",
    ]

    marks_titles = [
        "marks card",
        "statement of marks",
        "grade sheet",
        "marks statement",
        "statement of grades",
    ]

    # Explicit titles outrank generic academic terms in OCR text.
    for title in bonafide_titles:
        if title in first_part:
            return "BONAFIDE_CERT", 0.98

    for title in marks_titles:
        if title in first_part:
            return "MARKS_CARD", 0.98

    keyword_groups = {
        "INCOME_CERT": ([
            "income certificate",
            "annual income",
            "family income",
            "tahsildar",
            "revenue department",
            "gross income",
            "revenue inspector",
        ], 2),

        "CASTE_CERT": ([
            "caste certificate",
            "community certificate",
            "scheduled caste",
            "scheduled tribe",
            "backward class",
            "category-1",
            "category 2a",
            "category 3a",
            "sub-caste",
        ], 2),

        "EWS_CERT": ([
            "economically weaker sections",
            "ews certificate",
            "gross annual family income does not exceed",
            "financial year",
        ], 3),

        "BANK_PASSBOOK": ([
            "passbook",
            "bank of",
            "ifsc code",
            "account number",
            "savings bank",
            "branch name",
            "micr code",
            "statement of account",
        ], 2),

        "AADHAAR_CARD": ([
            "aadhaar",
            "unique identification authority",
            "uidai",
            "enrollment no",
            "mera aadhaar meri pehchan",
        ], 2),

        "DOMICILE_CERT": ([
            "domicile certificate",
            "residence certificate",
            "ordinarily resident",
            "permanent resident",
        ], 2),

        "DISABILITY_CERT": ([
            "disability certificate",
            "person with disability",
            "persons with disabilities",
            "percentage of disability",
            "benchmark disability",
        ], 2),

        "COLLEGE_ADMISSION": ([
            "admission",
            "admission order",
            "admission receipt",
            "fee receipt",
            "allotment order",
            "provisional admission",
            "admitted to",
            "college admission",
        ], 2),
    }

    for doc_type, (keywords, points) in keyword_groups.items():
        for keyword in keywords:
            if keyword in text_lower:
                scores[doc_type] += points

    for keyword in [
        "marks card",
        "grade sheet",
        "statement of marks",
        "marks obtained",
        "controller of examinations",
    ]:
        if keyword in text_lower:
            scores["MARKS_CARD"] += 3

    for keyword in [
        "cgpa",
        "sgpa",
        "percentage",
        "register no",
        "usn",
        "examination",
        "semester",
    ]:
        if keyword in text_lower:
            scores["MARKS_CARD"] += 1

    for keyword in [
        "bonafide student",
        "studying in class",
        "studying in semester",
        "regular student",
        "is a student of",
        "is studying in",
        "currently studying",
        "pursuing",
        "academic year",
        "institution",
    ]:
        if keyword in text_lower:
            scores["BONAFIDE_CERT"] += 2

    best_type = max(scores, key=scores.get)
    best_score = scores[best_type]

    if best_score < 2:
        return (expected_type or "UNKNOWN", 0.3)

    ranked = sorted(scores.values(), reverse=True)

    if len(ranked) > 1 and ranked[0] == ranked[1]:
        return (expected_type or "UNKNOWN", 0.4)

    return best_type, min(1.0, best_score / 6.0)


def _extract_certificate_number(raw_text: str) -> str | None:
    match = re.search(
        r"\b(RD\d{8,15}|[A-Z]{2,4}[0-9][A-Z0-9/-]{5,19})\b",
        raw_text or "",
        re.IGNORECASE
    )

    return match.group(1).strip() if match else None


def _extract_person_name(raw_text: str) -> str | None:
    """
    Extract applicant name from inline or next-line OCR labels.
    Supports marks cards, income certificates, bonafide certificates,
    and bank passbooks.
    """

    text = raw_text or ""

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    label_pattern = re.compile(
        r"^(?:name\s+of\s+candidate|student\s+name|candidate\s+name|"
        r"applicant\s+name|account\s+holder|name|to)\s*[:\-]?\s*(.*?)$",
        re.IGNORECASE
    )

    for index, line in enumerate(lines):
        match = label_pattern.match(line)

        if not match:
            continue

        candidate = match.group(1).strip()

        # Handle OCR where the label and name are on separate lines.
        if not candidate and index + 1 < len(lines):
            candidate = lines[index + 1].strip()

        candidate = candidate.strip(" .,:;-")

        if (
            candidate
            and 2 <= len(candidate.split()) <= 5
            and re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,60}", candidate)
        ):
            return candidate

    # Handle certificate wording such as:
    # "This is to certify that Sri / Smt Rahul Sharma, son of..."
    pattern = (
        r"(?:this\s+is\s+to\s+certify\s+that|certified\s+that|"
        r"certify\s+that|student)\s+"
        r"(?:mr\.?|mrs\.?|ms\.?|kumari|sri|smt|shri|dr|master)?(?:\s*/\s*(?:sri|smt|mr|ms))?\s*"
        r"([A-Za-z][A-Za-z .'-]{2,40}?)"
        r"(?=\s*,?\s+(?:is|son\s+of|daughter\s+of|s/o|d/o|bearing|studying|pursuing|residing)\b)"
    )

    match = re.search(pattern, text, re.IGNORECASE)

    if match:
        value = match.group(1).strip(" .,:;-")

        if 2 <= len(value.split()) <= 5:
            return value

    return None


def extract_income_certificate(raw_text: str) -> dict:
    """Extract fields from an Income Certificate."""

    text = raw_text or ""

    data = {
        "applicant_name": _extract_person_name(text),
        "annual_income": None,
        "certificate_number": _extract_certificate_number(text),
        "issue_date": None,
        "expiry_date": None,
        "validity_status": "VALIDITY_UNCLEAR",
    }

    income_patterns = [
        r"(?:annual\s+family\s+income|annual\s+income|gross\s+income|family\s+income|income\s+is|income)\s*[:\-]?\s*(?:rs\.?|₹|inr)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
        r"(?:sum\s+of\s+rupees|rupees)\s*[:\-]?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
    ]

    for pattern in income_patterns:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            try:
                data["annual_income"] = float(
                    match.group(1).replace(",", "")
                )
                break
            except ValueError:
                pass

    issue_match = re.search(
        r"(?:date\s+of\s+issue|issue\s+date|issued\s+on)\s*[:\-]?\s*([0-9]{1,4}[/-][0-9/-]{5,9}|[0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})",
        text,
        re.IGNORECASE
    )

    data["issue_date"] = parse_date_safe(
        issue_match.group(1) if issue_match else text
    )

    expiry_match = re.search(
        r"(?:valid\s+up\s+to|valid\s+until|expiry\s+date|valid\s+upto|validity)\s*[:\-]?\s*([0-9]{1,4}[/-][0-9/-]{5,9}|[0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})",
        text,
        re.IGNORECASE
    )

    if expiry_match:
        data["expiry_date"] = parse_date_safe(expiry_match.group(1))

    status, expiry = determine_validity_status(
        data["issue_date"],
        data["expiry_date"],
        "INCOME_CERT"
    )

    data["validity_status"] = status

    if expiry:
        data["expiry_date"] = expiry

    return data


def extract_marks_card(raw_text: str) -> dict:
    """Extract fields from a Marks Card / Grade Sheet."""

    text = raw_text or ""

    data = {
        "applicant_name": _extract_person_name(text),
        "register_number": None,
        "institution_name": None,
        "academic_year": None,
        "percentage": None,
        "cgpa": None,
        "sgpa": None,
        "total_marks": None,
        "max_marks": None,
        "pass_status": "PASS",
        "validity_status": "EXPIRY_NOT_APPLICABLE",
    }

    reg_match = re.search(
        r"\b(?:USN|Roll\s*(?:No|Number)|Reg(?:ister)?\s*(?:No|Number))\s*[:. -]\s*([A-Z0-9/-]{6,20})\b",
        text,
        re.IGNORECASE
    )

    if reg_match:
        data["register_number"] = reg_match.group(1).strip()
    else:
        usn_match = re.search(
            r"\b(1[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{3})\b",
            text,
            re.IGNORECASE
        )

        if usn_match:
            data["register_number"] = usn_match.group(1).upper()

    for field, pattern in [
        ("cgpa", r"\b(?:CGPA|Cumulative\s+Grade\s+Point\s+Average)\s*[:. -]\s*([0-9]{1,2}(?:\.[0-9]{1,2})?)"),
        ("sgpa", r"\b(?:SGPA|Semester\s+Grade\s+Point\s+Average)\s*[:. -]\s*([0-9]{1,2}(?:\.[0-9]{1,2})?)"),
        ("percentage", r"\b(?:Percentage|Aggregate|Total\s+Percentage)\s*[:. -]\s*([0-9]{1,3}(?:\.[0-9]{1,2})?)\s*%?"),
    ]:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            try:
                data[field] = float(match.group(1))
            except ValueError:
                pass

    marks_match = re.search(
        r"\b([0-9]{2,4})\s*/\s*([0-9]{2,4})\b",
        text
    )

    if marks_match:
        total, maximum = map(float, marks_match.groups())

        if total <= maximum and maximum > 100:
            data["total_marks"] = total
            data["max_marks"] = maximum

            if data["percentage"] is None:
                data["percentage"] = round(
                    total / maximum * 100,
                    2
                )

    academic_match = re.search(
        r"\b(20[0-9]{2}\s*[-–/]\s*20?[0-9]{2})\b",
        text
    )

    if academic_match:
        data["academic_year"] = re.sub(
            r"\s+",
            "",
            academic_match.group(1)
        )

    institution_match = re.search(
        r"(?:College|Institute|University|School)\s*[:\-]?\s*([A-Za-z][A-Za-z\s,&.'-]{4,70})",
        text,
        re.IGNORECASE
    )

    if institution_match:
        data["institution_name"] = institution_match.group(1).strip(
            " .,:;-"
        )

    if re.search(r"\b(fail|failed)\b", text, re.IGNORECASE):
        data["pass_status"] = "FAIL"
    elif re.search(
        r"\b(pass|passed|distinction|first class)\b",
        text,
        re.IGNORECASE
    ):
        data["pass_status"] = "PASS"

    return data


def extract_caste_certificate(raw_text: str) -> dict:
    """Extract fields from Caste / Category / EWS Certificates."""

    text = raw_text or ""

    data = {
        "applicant_name": _extract_person_name(text),
        "caste_category": None,
        "certificate_number": _extract_certificate_number(text),
        "issue_date": parse_date_safe(text),
        "expiry_date": None,
        "validity_status": "VALIDITY_UNCLEAR",
    }

    category_match = re.search(
        r"\b(SC|ST|Scheduled\s+Caste|Scheduled\s+Tribe|OBC|Other\s+Backward\s+Classes?|Category\s*[-:]?\s*(?:1|I|2A|2B|3A|3B)|EWS)\b",
        text,
        re.IGNORECASE
    )

    if category_match:
        value = category_match.group(1).upper()

        if "SCHEDULED CASTE" in value:
            value = "SC"
        elif "SCHEDULED TRIBE" in value:
            value = "ST"
        elif "OTHER BACKWARD" in value:
            value = "OBC"

        data["caste_category"] = value

    expiry_match = re.search(
        r"(?:valid\s+up\s+to|valid\s+until|expiry\s+date)\s*[:\-]?\s*([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4})",
        text,
        re.IGNORECASE
    )

    if expiry_match:
        data["expiry_date"] = parse_date_safe(expiry_match.group(1))

    doc_type = (
        "EWS_CERT"
        if re.search(r"\bEWS\b|economically weaker", text, re.IGNORECASE)
        else "CASTE_CERT"
    )

    data["validity_status"], _ = determine_validity_status(
        data["issue_date"],
        data["expiry_date"],
        doc_type
    )

    return data


def extract_bonafide_certificate(raw_text: str) -> dict:
    """Extract fields from a Bonafide / Study Certificate."""

    text = raw_text or ""

    data = {
        "applicant_name": _extract_person_name(text),
        "institution_name": None,
        "register_number": None,
        "academic_year": None,
        "issue_date": parse_date_safe(text),
        "validity_status": "VALIDITY_UNCLEAR",
    }

    reg_match = re.search(
        r"\b(?:Roll\s*(?:No|Number)|USN|Reg(?:ister)?\s*(?:No|Number)|Admission\s*No)\s*[:. -]\s*([A-Z0-9/-]{5,20})\b",
        text,
        re.IGNORECASE
    )

    if reg_match:
        data["register_number"] = reg_match.group(1).strip()

    academic_match = re.search(
        r"\b(20[0-9]{2}\s*[-–/]\s*20?[0-9]{2})\b",
        text
    )

    if academic_match:
        data["academic_year"] = re.sub(
            r"\s+",
            "",
            academic_match.group(1)
        )

    institution_match = re.search(
        r"([A-Z][A-Za-z0-9&.,' -]*(?:College|Institute|University))",
        text
    )

    if institution_match:
        data["institution_name"] = institution_match.group(1).strip(
            " .,:;-"
        )
    else:
        institution_match = re.search(
            r"(?:institution|college|institute|university)\s*[:\-]\s*([^\n,]{4,90})",
            text,
            re.IGNORECASE
        )

        if institution_match:
            data["institution_name"] = institution_match.group(1).strip()

    data["validity_status"], _ = determine_validity_status(
        data["issue_date"],
        None,
        "BONAFIDE_CERT"
    )

    return data


def extract_bank_passbook(raw_text: str) -> dict:
    """Extract fields from a Bank Passbook / Cheque."""

    text = raw_text or ""

    data = {
        "applicant_name": _extract_person_name(text),
        "bank_account_no": None,
        "bank_ifsc": None,
        "validity_status": "EXPIRY_NOT_APPLICABLE",
    }

    ifsc_match = re.search(
        r"\b([A-Z]{4}0[A-Z0-9]{6})\b",
        text,
        re.IGNORECASE
    )

    if ifsc_match:
        data["bank_ifsc"] = ifsc_match.group(1).upper()

    account_match = re.search(
        r"(?:Account\s*(?:No|Number|#)|A/C\s*(?:No|Number)?|Acc\s*No)\s*[:. -]\s*([0-9]{9,18})",
        text,
        re.IGNORECASE
    )

    if account_match:
        data["bank_account_no"] = account_match.group(1)

    return data


def extract_aadhaar_card(raw_text: str) -> dict:
    """Extract fields from an Aadhaar card / UIDAI document."""
    text = raw_text or ""
    data = {
        "applicant_name": _extract_person_name(text),
        "aadhaar_last_four": None,
        "dob": parse_date_safe(text),
        "gender": None,
        "validity_status": "EXPIRY_NOT_APPLICABLE",
    }

    # Match Aadhaar number (e.g. 1234 5678 4321 or XXXX-XXXX-4321 or XXXX XXXX 4321)
    aadhaar_match = re.search(r'\b(?:[0-9]{4}|[Xx*]{4})[\s-](?:[0-9]{4}|[Xx*]{4})[\s-]([0-9]{4})\b', text)
    if aadhaar_match:
        data["aadhaar_last_four"] = aadhaar_match.group(1)
    else:
        aadhaar_near = re.search(r'(?:aadhaar|uid|vid)[\s\w:]*?([0-9]{4})\b', text, re.IGNORECASE)
        if aadhaar_near:
            data["aadhaar_last_four"] = aadhaar_near.group(1)

    gender_match = re.search(r'\b(male|female|transgender)\b', text, re.IGNORECASE)
    if gender_match:
        data["gender"] = gender_match.group(1).capitalize()

    return data


def extract_college_admission(raw_text: str) -> dict:
    """Extract fields from a College Admission / Fee Receipt / Allotment Document."""
    text = raw_text or ""
    data = {
        "applicant_name": _extract_person_name(text),
        "institution_name": None,
        "register_number": None,
        "academic_year": None,
        "issue_date": parse_date_safe(text),
        "validity_status": "VALID",
    }

    reg_match = re.search(
        r"\b(?:Roll\s*(?:No|Number)|USN|Reg(?:ister)?\s*(?:No|Number)|Admission\s*No|Application\s*No)\s*[:. -]\s*([A-Z0-9/-]{5,20})\b",
        text,
        re.IGNORECASE
    )
    if reg_match:
        data["register_number"] = reg_match.group(1).strip()

    academic_match = re.search(r"\b(20[0-9]{2}\s*[-–/]\s*20?[0-9]{2})\b", text)
    if academic_match:
        data["academic_year"] = re.sub(r"\s+", "", academic_match.group(1))

    institution_match = re.search(
        r"([A-Z][A-Za-z0-9&.,' -]*(?:College|Institute|University|School))",
        text
    )
    if institution_match:
        data["institution_name"] = institution_match.group(1).strip(" .,:;-")

    return data


def extract_document_info(
    raw_text: str,
    expected_type: str = None
) -> dict:
    """
    Classify a document and run its matching field extractor.

    expected_type selects the parser for the requested upload slot, but the
    independently detected type is retained for the verification engine.
    """

    raw_text = raw_text or ""

    detected_type, confidence = classify_document_type(
        raw_text,
        expected_type
    )

    parser_type = expected_type or detected_type

    if parser_type == "INCOME_CERT":
        fields = extract_income_certificate(raw_text)

    elif parser_type in ("MARKS_CARD", "GRADE_SHEET"):
        fields = extract_marks_card(raw_text)

    elif parser_type in ("CASTE_CERT", "EWS_CERT"):
        fields = extract_caste_certificate(raw_text)

    elif parser_type in ("BONAFIDE_CERT", "STUDY_CERT"):
        fields = extract_bonafide_certificate(raw_text)

    elif parser_type == "BANK_PASSBOOK":
        fields = extract_bank_passbook(raw_text)

    elif parser_type in ("AADHAAR_CARD", "IDENTITY_PROOF"):
        fields = extract_aadhaar_card(raw_text)

    elif parser_type in ("COLLEGE_ADMISSION", "ADMISSION_RECEIPT", "ADMISSION_LETTER"):
        fields = extract_college_admission(raw_text)

    else:
        fields = {
            "applicant_name": _extract_person_name(raw_text),
            "validity_status": "VALIDITY_UNCLEAR",
            "issue_date": parse_date_safe(raw_text),
        }

    fields["detected_document_type"] = detected_type
    fields["classification_confidence"] = confidence

    return fields
