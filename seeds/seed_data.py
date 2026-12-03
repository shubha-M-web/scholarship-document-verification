"""
Database Seeder with Authentic Scholarship Portals, Live Government Schemes,
CSR Initiatives, Eligibility Rules, Document Requirements, and Demo Accounts.
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json
from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from database import query_db, execute_db

def seed_all():
    print("Seeding scholarship sources...")
    sources = [
        ("National Scholarship Portal (NSP)", "Central Govt", "https://scholarships.gov.in", "https://scholarships.gov.in/public/api"),
        ("Karnataka State Scholarship Portal (SSP)", "State Govt", "https://ssp.postmatric.karnataka.gov.in", None),
        ("AICTE Portal", "Central Govt", "https://www.aicte-india.org", None),
        ("Tata Capital CSR", "CSR / Foundation", "https://www.tatacapital.com/csr", None),
        ("Reliance Foundation", "CSR / Foundation", "https://www.reliancefoundation.org", None),
        ("Infosys Foundation", "CSR / Foundation", "https://www.infosys.com/infosys-foundation", None),
    ]

    source_ids = {}
    for name, stype, url, api in sources:
        existing = query_db("SELECT id FROM scholarship_sources WHERE name = %s", (name,), one=True)
        if existing:
            source_ids[name] = existing["id"]
        else:
            sid = execute_db("""
                INSERT INTO scholarship_sources (name, source_type, base_url, api_feed_endpoint, is_authorized, last_synced_at)
                VALUES (%s, %s, %s, %s, 1, CURRENT_TIMESTAMP)
            """, (name, stype, url, api))
            source_ids[name] = sid

    print("Seeding default Admin and Student accounts...")
    # Admin User
    admin_user = query_db("SELECT id FROM users WHERE email = %s", ("admin@scholarships.gov.in",), one=True)
    if not admin_user:
        admin_uid = execute_db("""
            INSERT INTO users (email, password_hash, role, is_active)
            VALUES (%s, %s, 'admin', 1)
        """, ("admin@scholarships.gov.in", generate_password_hash("Admin@2026", method="scrypt")))
        execute_db("""
            INSERT INTO admins (user_id, full_name, department, permissions)
            VALUES (%s, 'Dr. Sunita Rao', 'State Scholarship Verification Directorate', '["ALL"]')
        """, (admin_uid,))
    else:
        admin_uid = admin_user["id"]

    # Student User
    student_user = query_db("SELECT id FROM users WHERE email = %s", ("student.rahul@example.com",), one=True)
    if not student_user:
        st_uid = execute_db("""
            INSERT INTO users (email, password_hash, role, is_active)
            VALUES (%s, %s, 'student', 1)
        """, ("student.rahul@example.com", generate_password_hash("Student@2026", method="scrypt")))

        sp_id = execute_db("""
            INSERT INTO student_profiles (
                user_id, full_name, dob, gender, phone, aadhaar_last_four, state, district,
                address, pincode, category, sub_caste, religion, is_minority, is_pwd,
                annual_family_income, father_name, mother_name, bank_name, bank_account_no, bank_ifsc
            ) VALUES (
                %s, 'Rahul Sharma', '2004-05-15', 'Male', '9876543210', '4321', 'Karnataka', 'Bengaluru Urban',
                '#42, 3rd Cross, Malleshwaram', '560003', 'OBC', 'Category 2A', 'Hindu', 0, 0,
                180000.00, 'Ramesh Sharma', 'Lalitha Sharma', 'State Bank of India', '38947291048', 'SBIN0040123'
            )
        """, (st_uid,))

        execute_db("""
            INSERT INTO education_details (
                student_profile_id, education_level, institution_name, institution_state, institution_district,
                board_or_university, course_name, branch_or_specialization, academic_year, current_year_or_sem,
                grading_type, score_value, total_marks, max_marks, register_number, is_current
            ) VALUES (
                %s, 'Undergraduate', 'R V College of Engineering', 'Karnataka', 'Bengaluru Urban',
                'Visvesvaraya Technological University', 'Bachelor of Engineering', 'Computer Science and Engineering',
                '2024-2025', 'Semester 5', 'CGPA', 8.50, NULL, NULL, '1RV22CS088', 1
            )
        """, (sp_id,))
        print("Demo student 'student.rahul@example.com' created.")

    print("Seeding authentic scholarships, criteria & document rules...")
    today = date.today()

    scholarship_data = [
        {
            "name": "Karnataka SSP Post-Matric Scholarship for Backward Classes (OBC/Cat-1/2A/3A)",
            "code": "SSP-KAR-POSTMATRIC-2026",
            "provider": "Department of Backward Classes Welfare, Government of Karnataka",
            "category_type": "State",
            "source_name": "Karnataka State Scholarship Portal (SSP)",
            "official_source": "Centre for e-Governance, Karnataka",
            "official_url": "https://ssp.postmatric.karnataka.gov.in/",
            "application_mode": "EXTERNAL_PORTAL",
            "scholarship_amount": "₹25,000 to ₹40,000 per year (Fee Concession + Maintenance)",
            "opening_date": today - timedelta(days=20),
            "closing_date": today + timedelta(days=15),
            "description": "Financial assistance covering tuition fees and hostel maintenance for eligible backward classes students pursuing post-matric education in Karnataka.",
            "rules": {
                "min_pct": 50.0,
                "min_cgpa": 5.0,
                "max_income": 250000.0,
                "levels": ["PUC / 12th", "Diploma", "Undergraduate", "Postgraduate"],
                "categories": ["OBC", "Category 1", "Category 2A", "Category 2B", "Category 3A", "Category 3B"],
                "states": ["Karnataka"],
                "gender": "ALL",
                "pwd": False,
                "minority": False
            },
            "documents": [
                ("INCOME_CERT", "Income Certificate (Tahsildar RD Number)", True, "ALWAYS", "Valid within 5 years as per Karnataka Revenue rules", "Upload official digital certificate issued by Revenue Dept."),
                ("CASTE_CERT", "Caste / Category Certificate", True, "IF_CATEGORY_NOT_GENERAL", "Valid official certificate", "Issued by Tahsildar with RD number barcode."),
                ("MARKS_CARD", "Previous Year / Semester Marks Card", True, "ALWAYS", "Issued for preceding academic year", "Upload official statement of marks with register number."),
                ("BONAFIDE_CERT", "Study / Bonafide Certificate", False, "ALWAYS", "Academic Year 2024-2025", "Signed and stamped by College Principal/Dean (Optional)."),
                ("BANK_PASSBOOK", "Aadhaar-Seeded Bank Passbook Copy", True, "ALWAYS", "Active account", "Clear copy showing Account No, Name, and IFSC code.")
            ]
        },
        {
            "name": "Central Sector Scheme of Scholarship for College and University Students (CSSS)",
            "code": "NSP-CSSS-2026",
            "provider": "Department of Higher Education, Ministry of Education, Government of India",
            "category_type": "Central",
            "source_name": "National Scholarship Portal (NSP)",
            "official_source": "National Scholarship Portal (scholarships.gov.in)",
            "official_url": "https://scholarships.gov.in/",
            "application_mode": "EXTERNAL_PORTAL",
            "scholarship_amount": "₹12,000/yr for Graduation; ₹20,000/yr for Post-Graduation",
            "opening_date": today - timedelta(days=30),
            "closing_date": today + timedelta(days=7),
            "description": "Merit-cum-means scholarship for top percentile college students whose family income does not exceed ₹4.50 Lakhs per annum.",
            "rules": {
                "min_pct": 80.0,
                "min_cgpa": 8.0,
                "max_income": 450000.0,
                "levels": ["Undergraduate", "Postgraduate"],
                "categories": ["ALL"],
                "states": ["ALL"],
                "gender": "ALL",
                "pwd": False,
                "minority": False
            },
            "documents": [
                ("MARKS_CARD", "12th Board / Degree Final Marks Card", True, "ALWAYS", "Original marks sheet", "Must show 80th percentile or above."),
                ("INCOME_CERT", "Annual Income Certificate", True, "ALWAYS", "Valid for current financial year", "Issued by Competent Revenue Authority."),
                ("BONAFIDE_CERT", "Bonafide Student Certificate", False, "ALWAYS", "Current Academic Year", "Proof of regular full-time college enrolment (Optional)."),
                ("BANK_PASSBOOK", "Student Bank Account Passbook", True, "ALWAYS", "Active individual account", "Account must be seeded with Aadhaar for DBT.")
            ]
        },
        {
            "name": "AICTE Pragati Scholarship Scheme for Girl Students (Technical Degree)",
            "code": "AICTE-PRAGATI-DEGREE-2026",
            "provider": "All India Council for Technical Education (AICTE)",
            "category_type": "AICTE/UGC",
            "source_name": "AICTE Portal",
            "official_source": "AICTE & National Scholarship Portal",
            "official_url": "https://www.aicte-india.org/schemes/students-development-schemes/Pragati",
            "application_mode": "INTERNAL",
            "scholarship_amount": "₹50,000 per year for every year of technical study",
            "opening_date": today - timedelta(days=10),
            "closing_date": today + timedelta(days=25),
            "description": "Empowering young women pursuing professional degree programmes in AICTE-approved engineering and technology institutions.",
            "rules": {
                "min_pct": 60.0,
                "min_cgpa": 6.0,
                "max_income": 800000.0,
                "levels": ["Undergraduate", "Diploma"],
                "categories": ["ALL"],
                "states": ["ALL"],
                "gender": "Female",
                "pwd": False,
                "minority": False
            },
            "documents": [
                ("MARKS_CARD", "12th / Qualifying Exam Marks Card", True, "ALWAYS", "Official statement", "Marks card demonstrating eligibility for technical admission."),
                ("INCOME_CERT", "Family Income Certificate", True, "ALWAYS", "Current financial year", "Annual income not exceeding ₹8 Lakhs from all sources."),
                ("BONAFIDE_CERT", "AICTE Institution Bonafide Certificate", False, "ALWAYS", "Academic Year 2024-2025", "Signed by Head of Institution (Optional)."),
                ("AADHAAR_CARD", "Aadhaar Card Copy", True, "ALWAYS", "Valid UIDAI document", "Identity and gender verification.")
            ]
        },
        {
            "name": "Tata Capital Pankh Scholarship for Professional Courses",
            "code": "TATA-PANKH-PROF-2026",
            "provider": "Tata Capital Limited & Tata Community Initiatives Trust",
            "category_type": "CSR",
            "source_name": "Tata Capital CSR",
            "official_source": "Tata Capital Corporate Social Responsibility",
            "official_url": "https://www.tatacapital.com/csr/pankh-scholarship.html",
            "application_mode": "INTERNAL",
            "scholarship_amount": "Up to ₹50,000 or 80% of annual course fees",
            "opening_date": today - timedelta(days=15),
            "closing_date": today + timedelta(days=3),
            "description": "CSR scholarship for meritorious students from economically weaker sections enrolled in professional undergraduate degree courses (Engineering, Medical, Law).",
            "rules": {
                "min_pct": 60.0,
                "min_cgpa": 6.0,
                "max_income": 400000.0,
                "levels": ["Undergraduate"],
                "categories": ["ALL"],
                "states": ["ALL"],
                "gender": "ALL",
                "pwd": False,
                "minority": False
            },
            "documents": [
                ("MARKS_CARD", "Previous Academic Year Marks Card", True, "ALWAYS", "Latest semester or 12th card", "Must demonstrate minimum 60% aggregate."),
                ("INCOME_CERT", "Income Certificate / Salary Slip / ITR", True, "ALWAYS", "Valid for current financial year", "Document showing family income ≤ ₹4,00,000."),
                ("BONAFIDE_CERT", "College Admission / Bonafide Proof", False, "ALWAYS", "Current Academic Year", "Proof of enrolment in professional degree course (Optional)."),
                ("BANK_PASSBOOK", "Student Bank Account Passbook", True, "ALWAYS", "Active account", "For scholarship fund disbursement.")
            ]
        },
        {
            "name": "Reliance Foundation Undergraduate Scholarship",
            "code": "RELIANCE-UG-SCHOLAR-2026",
            "provider": "Reliance Foundation",
            "category_type": "CSR",
            "source_name": "Reliance Foundation",
            "official_source": "Reliance Foundation Educational Trust",
            "official_url": "https://www.reliancefoundation.org/scholarships",
            "application_mode": "INTERNAL",
            "scholarship_amount": "Up to ₹2,00,000 over the complete degree programme",
            "opening_date": today - timedelta(days=25),
            "closing_date": today + timedelta(days=30),
            "description": "Prestigious CSR scholarship programme selecting 5,000 undergraduate scholars across India based on merit, aptitude, and financial need.",
            "rules": {
                "min_pct": 60.0,
                "min_cgpa": 6.0,
                "max_income": 1500000.0,
                "levels": ["Undergraduate"],
                "categories": ["ALL"],
                "states": ["ALL"],
                "gender": "ALL",
                "pwd": False,
                "minority": False
            },
            "documents": [
                ("MARKS_CARD", "Class 12 Board Marks Card", True, "ALWAYS", "Official board marks sheet", "Minimum 60% aggregate in 12th standard."),
                ("INCOME_CERT", "Official Family Income Certificate", True, "ALWAYS", "Valid revenue certificate", "Household income proof (priority under ₹2.5L)."),
                ("AADHAAR_CARD", "Aadhaar Card Copy", True, "ALWAYS", "Valid UIDAI document", "Mandatory identity and biometric KYC proof."),
                ("BONAFIDE_CERT", "Current Enrolment Bonafide Certificate", False, "ALWAYS", "Academic Year 2024-2025", "Optional study certificate from current institution."),
                ("COLLEGE_ADMISSION", "College Admission Receipt / Allotment Letter", False, "ALWAYS", "Academic Year 2024-2025", "Optional college fee receipt or seat allotment letter.")
            ]
        },
        {
            "name": "Pre-Matric Scholarship Scheme for SC & ST Students (Classes 9-10)",
            "code": "NSP-PREMATRIC-SCST-2026",
            "provider": "Ministry of Social Justice and Empowerment, Government of India",
            "category_type": "Central",
            "source_name": "National Scholarship Portal (NSP)",
            "official_source": "Ministry of Social Justice & Empowerment",
            "official_url": "https://scholarships.gov.in/",
            "application_mode": "INTERNAL",
            "scholarship_amount": "₹3,500 to ₹7,000 per annum + Book grant",
            "opening_date": today - timedelta(days=40),
            "closing_date": today + timedelta(days=1),
            "description": "Supporting children belonging to Scheduled Castes and Scheduled Tribes studying in classes 9 and 10 to reduce school dropout rates.",
            "rules": {
                "min_pct": 50.0,
                "min_cgpa": 5.0,
                "max_income": 250000.0,
                "levels": ["Class 1-10"],
                "categories": ["SC", "ST"],
                "states": ["ALL"],
                "gender": "ALL",
                "pwd": False,
                "minority": False
            },
            "documents": [
                ("CASTE_CERT", "SC/ST Caste Certificate", True, "ALWAYS", "Permanent / Valid Certificate", "Certificate in student or father's name."),
                ("INCOME_CERT", "Family Income Certificate", True, "ALWAYS", "Current revenue certificate", "Annual income not exceeding ₹2.5 Lakhs."),
                ("MARKS_CARD", "Class 8 or 9 Annual Marks Card", True, "ALWAYS", "Preceding academic year", "Official school report card."),
                ("BONAFIDE_CERT", "School Study / Bonafide Certificate", False, "ALWAYS", "Current academic year", "Signed by School Headmaster / Principal (Optional).")
            ]
        }
    ]

    for item in scholarship_data:
        existing = query_db("SELECT id FROM scholarships WHERE code = %s", (item["code"],), one=True)
        src_id = source_ids.get(item["source_name"])
        if existing:
            sch_id = existing["id"]
        else:
            sch_id = execute_db("""
                INSERT INTO scholarships (
                    source_id, name, code, provider, description, category_type,
                    official_source, official_url, application_mode, scholarship_amount,
                    opening_date, closing_date, is_verified_source, is_active, last_verified_at
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, 1, CURRENT_TIMESTAMP
                )
            """, (
                src_id, item["name"], item["code"], item["provider"], item["description"],
                item["category_type"], item["official_source"], item["official_url"],
                item["application_mode"], item["scholarship_amount"],
                item["opening_date"], item["closing_date"]
            ))

            # Seed Eligibility Rules
            r = item["rules"]
            execute_db("""
                INSERT INTO eligibility_rules (
                    scholarship_id, min_percentage, min_cgpa, max_annual_income,
                    allowed_education_levels, allowed_categories, allowed_states,
                    allowed_gender, requires_pwd, requires_minority
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
            """, (
                sch_id, r["min_pct"], r["min_cgpa"], r["max_income"],
                json.dumps(r["levels"]), json.dumps(r["categories"]), json.dumps(r["states"]),
                r["gender"], 1 if r["pwd"] else 0, 1 if r["minority"] else 0
            ))

            # Seed Document Requirements
            for doc_type, doc_name, is_mand, cond, val_req, inst in item["documents"]:
                execute_db("""
                    INSERT INTO scholarship_document_requirements (
                        scholarship_id, document_type, document_name, is_mandatory,
                        condition_rule, validity_requirement, instruction
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s
                    )
                """, (sch_id, doc_type, doc_name, 1 if is_mand else 0, cond, val_req, inst))

    print("Scholarships, rules, and document requirements seeded successfully.")

if __name__ == "__main__":
    from database import init_db
    init_db()
    seed_all()
