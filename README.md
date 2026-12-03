# Smart Scholarship Discovery & Real-Time Document Verification System

An intelligent, full-stack web application designed to solve two critical challenges faced by students:
1. **Discovery & Eligibility Awareness**: Discovering scholarships from National, State, University, and CSR portals matching education level, category, income, and academic merits.
2. **Real-Time Upload Verification**: Validating documents (Income, Caste, Marks Cards, Aadhaar, Bonafide, College Admission) immediately at upload time using **Tesseract OCR**, **OpenCV**, and **PyMuPDF**, preventing application rejections due to expired certificates, document type errors, or profile mismatches.

---

## 1. System Architecture & Features

```
+-----------------------------------------------------------------------------------+
|                                  WEB FRONTEND                                     |
|           HTML5 + Bootstrap 5 + Vanilla JS (Real-Time AJAX Document Upload)       |
+-----------------------------------------------------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------------+
|                                 FLASK BACKEND                                     |
|  - auth_routes: Scrypt Password Hashing, Session Auth, Profile Management        |
|  - student_routes: Dashboard, Scholarship Discovery, Dynamic Checklist, Apply    |
|  - admin_routes: Scholarship CRUD, Student Records, Manual Review Queue, Auditing |
+-----------------------------------------------------------------------------------+
          |                                  |                         |
          v                                  v                         v
+----------------------+         +-----------------------+   +----------------------+
|  ELIGIBILITY ENGINE  |         |   OCR & CV PIPELINE   |   | VERIFICATION ENGINE  |
| - Education Level    |         | - OpenCV Denoising    |   | - Fuzzy Name Match   |
| - Category & State   |         | - Tesseract OCR 5.5   |   | - Expiry/Validity    |
| - Income Ceiling     |         | - PyMuPDF Extraction  |   | - USN / Academic Yr  |
| - Minimum Marks/CGPA |         | - QR Code Detection   |   | - Aadhaar Last-4     |
| - Gender & PwD       |         | - Document Classifier |   | - Non-Destructive DB |
+----------------------+         +-----------------------+   +----------------------+
          |                                  |                         |
          +----------------------------------+-------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------------+
|                                 DATABASE LAYER                                    |
|      Dual-Engine: Production MySQL 8.0 (with Automatic SQLite Fallback)           |
|      16 Relational Tables: users, student_profiles, education_details,            |
|      scholarships, eligibility_rules, scholarship_document_requirements,          |
|      applications, application_documents, extracted_document_fields,               |
|      verification_results, notifications, manual_reviews, audit_logs              |
+-----------------------------------------------------------------------------------+
```

### Core Capabilities
- **Student Profile**: Supports School (Class 1–10), PUC (11–12), Diploma, Undergraduate (BE/BTech, MBBS, etc.), Postgraduate, and PhD with percentage, CGPA, SGPA, USN, and Aadhaar.
- **Dynamic Document Requirements**: Only relevant documents are requested per scholarship. Caste certificates are automatically waived for General category students; PwD and minority documents are only requested when applicable. Bonafide / Study Certificates and College Admission proofs are configured as **optional** supplementary documents and do not block final submission.
- **Real-Time Verification**:
  - **Marks Cards**: Extracts Percentage, CGPA, SGPA, Register No./USN, Academic Year, and checks minimum marks requirements (Mandatory).
  - **Income Certificates**: Checks annual family income ceiling and detects expired revenue certificates (Mandatory).
  - **Aadhaar Cards**: Matches name and verifies masked/plain last 4 digits against student profile.
  - **Bonafide & College Admission**: Validates institution, course, and active academic year (Optional - missing upload does not block submission).
- **Application Blocking & Replacement**: Final submission is blocked if mandatory documents fail verification. Students can upload replacements with automatic re-verification. Optional documents never block submission.
- **Non-Destructive Design**: Failed verification or rejected documents **never** delete or corrupt a student's database record.
- **Admin Review Queue**: Borderline variations and low-quality scans are sent for human manual review rather than unfairly rejecting genuine applicants.
- **External Portal Redirect**: Provides a pre-flight document readiness check and redirects students to official government portals (e.g. Karnataka SSP, NSP).

---

## 2. Technology Stack

- **Backend**: Python 3.12+ with Flask 3.1
- **Database**: MySQL 8.0 (dual-driver with SQLite fallback for zero-configuration testing)
- **Computer Vision & OCR**:
  - `pytesseract` & Tesseract OCR v5.5
  - `opencv-python` (Bilateral denoising, Otsu thresholding, skew correction, QR detection)
  - `PyMuPDF` / `fitz` (Digital PDF parsing & high-DPI rendering)
  - `Pillow` (Image processing)
- **Frontend**: HTML5, Bootstrap 5, Bootstrap Icons, responsive CSS, asynchronous AJAX upload workflow
- **Security**: Scrypt password hashing (`werkzeug.security`), CSRF protection, private document storage, role-based access control (`@login_required`, `@admin_required`)

---

## 3. Windows Installation & Setup Instructions

### Step 1: Install Python 3.12+
Download and install Python 3.12 or newer from [python.org](https://www.python.org/downloads/). Ensure **"Add python.exe to PATH"** is checked.

### Step 2: Install Tesseract OCR
1. Download the Windows installer from [UB-Mannheim Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki).
2. Install to the default directory: `C:\Program Files\Tesseract-OCR\`.
3. Verify installation in PowerShell:
   ```powershell
   & "C:\Program Files\Tesseract-OCR\tesseract.exe" --version
   ```

### Step 3: MySQL Database Setup
1. Start your local MySQL service (e.g. MySQL Server 8.0, XAMPP, or WAMP).
2. Connect to MySQL and create the database:
   ```sql
   CREATE DATABASE IF NOT EXISTS scholarship_verification_db
     CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
3. Import the production schema:
   ```powershell
   mysql -u root -p scholarship_verification_db < schema_mysql.sql
   ```
4. Configure `.env` in the project root:
   ```ini
   DB_TYPE=mysql
   MYSQL_HOST=localhost
   MYSQL_PORT=3306
   MYSQL_USER=root
   MYSQL_PASSWORD=your_password_here
   MYSQL_DB=scholarship_verification_db
   TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
   ```
*(Note: If MySQL is unavailable or blocked, the system automatically falls back to SQLite without crashing).*

### Step 4: Install Python Dependencies
```powershell
pip install -r requirements.txt
```

---

## 4. Exact PowerShell Commands to Run

### Initialize Database & Seed Authentic Scholarships
```powershell
Set-Location "C:\Users\shubh\.gemini\antigravity\scratch\scholarship_system"
python seeds/seed_data.py
```

### Run the Automated End-to-End Test Suite
```powershell
python tests/test_suite.py
```

### Start the Web Application
```powershell
python app.py
```
Open your browser at: **`http://localhost:5000`**

### Pre-Seeded Demonstration Accounts
| Role | Email | Password |
|---|---|---|
| **Admin** | `admin@scholarships.gov.in` | `Admin@2026` |
| **Student** | `student.rahul@example.com` | `Student@2026` |

---

## 5. Actual Test Execution Report

Executed on **15-Nov-2026** using `tests/test_suite.py`:

```
=======================================================
STARTING SCHOLARSHIP SYSTEM COMPREHENSIVE TEST SUITE
=======================================================

Generating all test documents...
Generated 13 test documents in storage/samples
  ✓ Test 1: Student registration & database persistence PASSED
  ✓ Test 2: Student login and protected session PASSED
  ✓ Test 3: General category exemption & conditional documents PASSED
  ✓ Test 4: Dynamic document requirements for Reliance Foundation PASSED
  ✓ Test 5: OCR Marks card extraction (CGPA, %, USN, Year) PASSED
  ✓ Test 6: OCR Income certificate extraction PASSED
  ✓ Test 7: OCR Aadhaar card extraction (Name, last 4 digits) PASSED
  ✓ Test 8: OCR College Admission document extraction PASSED
  ✓ Test 9: Expired certificate rejection PASSED
  ✓ Test 10: Wrong document type detection PASSED
  ✓ Test 11: Identity / Name mismatch rejection PASSED
  ✓ Test 12: USN / Register number mismatch rejection PASSED
  ✓ Test 13: Academic-year mismatch rejection PASSED
  ✓ Test 14: Unreadable document handling PASSED
  ✓ Test 15: Student persistence across document failures GUARANTEED (PASSED)
  ✓ Test 16: Mandatory Aadhaar blocks + Optional docs pass workflow PASSED
  ✓ Test 17: Document replacement & re-verification PASSED
  ✓ Test 18: Admin manual review queue & approval PASSED
  ✓ Test 19: External portal redirect information PASSED

----------------------------------------------------------------------
Ran 19 tests in 8.717s

OK
```

---

## 6. Directory Structure

```
scholarship_system/
├── app.py                      # Application entry point & factory
├── config.py                   # Environment, storage, and OCR configuration
├── database.py                 # Dual MySQL & SQLite connection manager
├── requirements.txt            # Python dependencies
├── .env                        # Active environment variables
├── .env.example                # Environment variables template
├── schema_mysql.sql            # Production MySQL 8.0 schema
├── schema_sqlite.sql           # SQLite compatible schema
├── README.md                   # Complete system documentation
├── core/
│   ├── auth.py                 # Authentication, password hashing, CSRF
│   ├── ocr_engine.py           # OpenCV preprocessing, Tesseract OCR, PDF rendering
│   ├── doc_extractors.py       # Specialized parsers (Income, Caste, Marks, Aadhaar, Admission)
│   ├── verification_engine.py  # Verification logic, fuzzy matching, cross-checking
│   ├── eligibility_engine.py   # Scholarship matching & dynamic document checklists
│   ├── deadline_service.py     # Notification service & deadline alerts
│   └── audit.py                # Security & activity audit logging
├── routes/
│   ├── auth_routes.py          # Register, Login, Profile, Logout
│   ├── student_routes.py       # Dashboard, Discovery, Apply, Upload, Status
│   └── admin_routes.py         # Dashboard, Student Mgmt, Scholarship CRUD, Manual Reviews
├── templates/
│   ├── base.html               # Main layout with responsive navbar & flash messages
│   ├── auth/                   # Login, Registration, Profile editor
│   ├── student/                # Dashboard, Discovery, Application upload, Status, Redirect
│   ├── admin/                  # Dashboard, Reviews, Students, Scholarships, Audit logs
│   └── errors/                 # 403, 404, 413, 500 error pages
├── static/
│   └── css/main.css            # Custom responsive styles & status indicators
├── seeds/
│   ├── seed_data.py            # Real scholarship catalogue (NSP, SSP, AICTE, Tata, Reliance)
│   └── demo_scholarships.py    # Demonstration test schemes
├── tests/
│   ├── test_generator.py       # Synthetic document generator (PDF & image certs)
│   └── test_suite.py           # 19 comprehensive automated test cases
└── storage/
    ├── documents/              # Secure private document storage (per-student)
    └── samples/                # Sample generated test documents
```
