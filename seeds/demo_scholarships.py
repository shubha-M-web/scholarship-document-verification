"""
Fictional scholarship records for testing the scholarship project.
These are NOT real scholarships and must never be presented as official schemes.
"""
import json
from datetime import date, timedelta

from database import query_db, execute_db


DEMO_SOURCE = "Project Demo Scholarships (Fictional)"
DEMO_NOTE = "Fictional demo data for project testing only - not a real scholarship."


def seed_demo_scholarships():
    print("Checking fictional demo scholarship records...")

    # Create a separate, clearly identified demo source.
    source = query_db(
        "SELECT id FROM scholarship_sources WHERE name = %s",
        (DEMO_SOURCE,),
        one=True
    )

    if source:
        source_id = source["id"]
    else:
        source_id = execute_db("""
            INSERT INTO scholarship_sources
                (name, source_type, base_url, is_authorized)
            VALUES (%s, %s, %s, 0)
        """, (
            DEMO_SOURCE,
            "DEMO",
            "https://example.invalid/demo-scholarships"
        ))

    today = date.today()

    # name, code, education level, minimum percentage, minimum CGPA,
    # maximum annual income, categories, state, gender, amount
    records = [
        ("School Support Scholarship - Classes 1 to 5", "DEMO-SCH-01", "Class 1-10", 0, 0, 300000, ["ALL"], ["ALL"], "ALL", "INR 5,000 per year"),
        ("School Merit Scholarship - Classes 6 to 8", "DEMO-SCH-02", "Class 1-10", 60, 0, 400000, ["ALL"], ["ALL"], "ALL", "INR 8,000 per year"),
        ("School Excellence Scholarship - Classes 9 to 10", "DEMO-SCH-03", "Class 1-10", 75, 0, 500000, ["ALL"], ["ALL"], "ALL", "INR 12,000 per year"),
        ("Karnataka School Support Scholarship", "DEMO-SCH-04", "Class 1-10", 50, 0, 250000, ["ALL"], ["Karnataka"], "ALL", "INR 7,500 per year"),
        ("School Scholarship for SC/ST Students", "DEMO-SCH-05", "Class 1-10", 0, 0, 300000, ["SC", "ST"], ["ALL"], "ALL", "INR 10,000 per year"),

        ("PUC First Year Merit Scholarship", "DEMO-PUC-01", "PUC / 12th", 60, 0, 400000, ["ALL"], ["ALL"], "ALL", "INR 10,000 per year"),
        ("PUC High Achiever Scholarship", "DEMO-PUC-02", "PUC / 12th", 80, 0, 600000, ["ALL"], ["ALL"], "ALL", "INR 20,000 per year"),
        ("PUC Excellence Scholarship", "DEMO-PUC-03", "PUC / 12th", 90, 0, 800000, ["ALL"], ["ALL"], "ALL", "INR 30,000 per year"),
        ("PUC Financial Assistance Scholarship", "DEMO-PUC-04", "PUC / 12th", 50, 0, 200000, ["ALL"], ["Karnataka"], "ALL", "INR 15,000 per year"),
        ("PUC Girls Education Scholarship", "DEMO-PUC-05", "PUC / 12th", 55, 0, 500000, ["ALL"], ["ALL"], "Female", "INR 18,000 per year"),

        ("Diploma Student Support Scholarship", "DEMO-DIP-01", "Diploma", 50, 0, 300000, ["ALL"], ["ALL"], "ALL", "INR 12,000 per year"),
        ("Diploma Merit Scholarship", "DEMO-DIP-02", "Diploma", 70, 0, 500000, ["ALL"], ["ALL"], "ALL", "INR 20,000 per year"),
        ("Diploma Technical Education Scholarship", "DEMO-DIP-03", "Diploma", 60, 0, 400000, ["ALL"], ["Karnataka"], "ALL", "INR 18,000 per year"),
        ("Diploma Girls Empowerment Scholarship", "DEMO-DIP-04", "Diploma", 50, 0, 600000, ["ALL"], ["ALL"], "Female", "INR 25,000 per year"),
        ("Diploma SC/ST Education Scholarship", "DEMO-DIP-05", "Diploma", 0, 0, 250000, ["SC", "ST"], ["ALL"], "ALL", "INR 15,000 per year"),

        ("Undergraduate Student Support Scholarship", "DEMO-UG-01", "Undergraduate", 50, 0, 400000, ["ALL"], ["ALL"], "ALL", "INR 15,000 per year"),
        ("Undergraduate Merit Scholarship", "DEMO-UG-02", "Undergraduate", 70, 0, 600000, ["ALL"], ["ALL"], "ALL", "INR 25,000 per year"),
        ("Undergraduate Excellence Scholarship", "DEMO-UG-03", "Undergraduate", 80, 0, 800000, ["ALL"], ["ALL"], "ALL", "INR 40,000 per year"),
        ("Undergraduate CGPA Achievement Scholarship", "DEMO-UG-04", "Undergraduate", 0, 7.5, 800000, ["ALL"], ["ALL"], "ALL", "INR 30,000 per year"),
        ("Karnataka Undergraduate Support Scholarship", "DEMO-UG-05", "Undergraduate", 60, 0, 300000, ["OBC", "Category 1", "Category 2A", "Category 2B", "Category 3A", "Category 3B"], ["Karnataka"], "ALL", "INR 20,000 per year"),

        ("Postgraduate Student Support Scholarship", "DEMO-PG-01", "Postgraduate", 50, 0, 400000, ["ALL"], ["ALL"], "ALL", "INR 20,000 per year"),
        ("Postgraduate Merit Scholarship", "DEMO-PG-02", "Postgraduate", 70, 0, 600000, ["ALL"], ["ALL"], "ALL", "INR 35,000 per year"),
        ("Postgraduate Excellence Scholarship", "DEMO-PG-03", "Postgraduate", 80, 0, 800000, ["ALL"], ["ALL"], "ALL", "INR 50,000 per year"),
        ("Postgraduate CGPA Scholarship", "DEMO-PG-04", "Postgraduate", 0, 7.5, 800000, ["ALL"], ["ALL"], "ALL", "INR 40,000 per year"),
        ("Postgraduate Women in Education Scholarship", "DEMO-PG-05", "Postgraduate", 55, 0, 600000, ["ALL"], ["ALL"], "Female", "INR 30,000 per year"),
    ]

    inserted = 0
    skipped = 0

    for name, code, level, min_pct, min_cgpa, max_income, categories, states, gender, amount in records:
        existing = query_db(
            "SELECT id FROM scholarships WHERE code = %s",
            (code,),
            one=True
        )

        if existing:
            skipped += 1
            continue

        scholarship_id = execute_db("""
            INSERT INTO scholarships (
                source_id, name, code, provider, description, category_type,
                official_source, official_url, application_mode,
                scholarship_amount, opening_date, closing_date,
                is_verified_source, verification_notes, is_active,
                last_verified_at
            ) VALUES (
                %s, %s, %s, %s, %s, 'DEMO',
                %s, %s, 'INTERNAL', %s, %s, %s,
                0, %s, 1, NULL
            )
        """, (
            source_id,
            name + " [DEMO - NOT A REAL SCHOLARSHIP]",
            code,
            "Project Demonstration Data",
            "Fictional scholarship created only to test eligibility matching and application workflows. This is not a real funding opportunity.",
            DEMO_SOURCE,
            "https://example.invalid/demo-scholarships",
            amount,
            today - timedelta(days=1),
            today + timedelta(days=90),
            DEMO_NOTE
        ))

        execute_db("""
            INSERT INTO eligibility_rules (
                scholarship_id, min_percentage, min_cgpa,
                max_annual_income, allowed_education_levels,
                allowed_categories, allowed_states, allowed_gender,
                requires_pwd, requires_minority
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0, 0)
        """, (
            scholarship_id,
            min_pct,
            min_cgpa,
            max_income,
            json.dumps([level]),
            json.dumps(categories),
            json.dumps(states),
            gender
        ))

        documents = [
            ("MARKS_CARD", "Previous Examination Marks Card", True, "ALWAYS",
             "Latest available marks card", "Upload the marks card for the relevant qualification."),
            ("INCOME_CERT", "Family Income Certificate", True, "ALWAYS",
             "Current valid certificate", "Upload a readable income certificate."),
            ("BONAFIDE_CERT", "Current Study / Bonafide Certificate", False, "ALWAYS",
             "Current academic year", "Upload a certificate from your institution (Optional)."),
            ("AADHAAR_CARD", "Identity Proof", False, "ALWAYS",
             "Valid identity document", "Optional for this fictional demonstration.")
        ]

        for doc_type, doc_name, mandatory, condition, validity, instruction in documents:
            execute_db("""
                INSERT INTO scholarship_document_requirements (
                    scholarship_id, document_type, document_name,
                    is_mandatory, condition_rule,
                    validity_requirement, instruction
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                scholarship_id, doc_type, doc_name,
                1 if mandatory else 0, condition, validity, instruction
            ))

        inserted += 1

    print(
        "Demo seeding complete. Added: "
        + str(inserted)
        + ", already present: "
        + str(skipped)
    )


if __name__ == "__main__":
    from database import init_db
    init_db()
    seed_demo_scholarships()
