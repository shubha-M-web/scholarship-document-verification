-- =====================================================================
-- SMART SCHOLARSHIP DISCOVERY & REAL-TIME DOCUMENT VERIFICATION SYSTEM
-- SQLite Schema (Full Compatibility Mirror of MySQL Schema)
-- =====================================================================

PRAGMA foreign_keys = ON;

-- 1. Users
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'student' CHECK(role IN ('student', 'admin')),
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- 2. Admins
CREATE TABLE IF NOT EXISTS admins (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  full_name TEXT NOT NULL,
  department TEXT DEFAULT 'Scholarship Verification Cell',
  permissions TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Student Profiles
CREATE TABLE IF NOT EXISTS student_profiles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  full_name TEXT NOT NULL,
  dob DATE NOT NULL,
  gender TEXT NOT NULL,
  phone TEXT,
  aadhaar_last_four TEXT,
  state TEXT NOT NULL,
  district TEXT NOT NULL,
  address TEXT,
  pincode TEXT,
  category TEXT NOT NULL,
  sub_caste TEXT,
  religion TEXT,
  is_minority INTEGER DEFAULT 0,
  is_pwd INTEGER DEFAULT 0,
  disability_type TEXT,
  disability_percentage REAL,
  annual_family_income REAL NOT NULL,
  father_name TEXT,
  mother_name TEXT,
  guardian_occupation TEXT,
  bank_name TEXT,
  bank_account_no TEXT,
  bank_ifsc TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_student_state_cat ON student_profiles(state, category);
CREATE INDEX IF NOT EXISTS idx_student_income ON student_profiles(annual_family_income);

-- 4. Education Details
CREATE TABLE IF NOT EXISTS education_details (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  student_profile_id INTEGER NOT NULL REFERENCES student_profiles(id) ON DELETE CASCADE,
  education_level TEXT NOT NULL,
  institution_name TEXT NOT NULL,
  institution_state TEXT,
  institution_district TEXT,
  board_or_university TEXT,
  course_name TEXT NOT NULL,
  branch_or_specialization TEXT,
  academic_year TEXT NOT NULL,
  current_year_or_sem TEXT NOT NULL,
  grading_type TEXT NOT NULL,
  score_value REAL NOT NULL,
  total_marks REAL,
  max_marks REAL,
  register_number TEXT NOT NULL,
  is_current INTEGER DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_edu_student ON education_details(student_profile_id);
CREATE INDEX IF NOT EXISTS idx_edu_reg_no ON education_details(register_number);
CREATE INDEX IF NOT EXISTS idx_edu_level ON education_details(education_level);

-- 5. Scholarship Sources
CREATE TABLE IF NOT EXISTS scholarship_sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  source_type TEXT NOT NULL,
  base_url TEXT NOT NULL,
  api_feed_endpoint TEXT,
  is_authorized INTEGER DEFAULT 1,
  last_synced_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Scholarships
CREATE TABLE IF NOT EXISTS scholarships (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER REFERENCES scholarship_sources(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  code TEXT UNIQUE NOT NULL,
  provider TEXT NOT NULL,
  description TEXT,
  category_type TEXT NOT NULL,
  official_source TEXT NOT NULL,
  official_url TEXT NOT NULL,
  application_mode TEXT DEFAULT 'INTERNAL',
  scholarship_amount TEXT NOT NULL,
  opening_date DATE NOT NULL,
  closing_date DATE NOT NULL,
  is_verified_source INTEGER DEFAULT 1,
  verification_notes TEXT,
  is_active INTEGER DEFAULT 1,
  last_verified_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_scholarship_code ON scholarships(code);
CREATE INDEX IF NOT EXISTS idx_scholarship_dates ON scholarships(opening_date, closing_date);

-- 7. Eligibility Rules
CREATE TABLE IF NOT EXISTS eligibility_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  scholarship_id INTEGER NOT NULL REFERENCES scholarships(id) ON DELETE CASCADE,
  min_percentage REAL DEFAULT 0.00,
  min_cgpa REAL DEFAULT 0.00,
  max_annual_income REAL,
  allowed_education_levels TEXT NOT NULL,
  allowed_categories TEXT NOT NULL,
  allowed_states TEXT NOT NULL,
  allowed_gender TEXT DEFAULT 'ALL',
  allowed_courses_branches TEXT,
  requires_pwd INTEGER DEFAULT 0,
  requires_minority INTEGER DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_rule_scholarship ON eligibility_rules(scholarship_id);

-- 8. Scholarship Document Requirements
CREATE TABLE IF NOT EXISTS scholarship_document_requirements (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  scholarship_id INTEGER NOT NULL REFERENCES scholarships(id) ON DELETE CASCADE,
  document_type TEXT NOT NULL,
  document_name TEXT NOT NULL,
  is_mandatory INTEGER DEFAULT 1,
  condition_rule TEXT DEFAULT 'ALWAYS',
  validity_requirement TEXT,
  instruction TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_docreq_scholarship ON scholarship_document_requirements(scholarship_id);
CREATE INDEX IF NOT EXISTS idx_docreq_type ON scholarship_document_requirements(document_type);

-- 9. Applications
CREATE TABLE IF NOT EXISTS applications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_number TEXT UNIQUE NOT NULL,
  student_profile_id INTEGER NOT NULL REFERENCES student_profiles(id) ON DELETE CASCADE,
  scholarship_id INTEGER NOT NULL REFERENCES scholarships(id) ON DELETE CASCADE,
  academic_year TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'DRAFT',
  submission_mode TEXT DEFAULT 'INTERNAL',
  submission_date TIMESTAMP,
  remarks TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_app_student ON applications(student_profile_id);
CREATE INDEX IF NOT EXISTS idx_app_scholarship ON applications(scholarship_id);
CREATE INDEX IF NOT EXISTS idx_app_status ON applications(status);

-- 10. Application Documents
CREATE TABLE IF NOT EXISTS application_documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
  document_type TEXT NOT NULL,
  original_filename TEXT NOT NULL,
  stored_filename TEXT NOT NULL,
  file_path TEXT NOT NULL,
  file_size_bytes INTEGER NOT NULL,
  mime_type TEXT NOT NULL,
  upload_version INTEGER DEFAULT 1,
  ocr_status TEXT DEFAULT 'PENDING',
  verification_status TEXT DEFAULT 'UNVERIFIED',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_appdoc_app ON application_documents(application_id);
CREATE INDEX IF NOT EXISTS idx_appdoc_type ON application_documents(document_type);

-- 11. Extracted Document Fields
CREATE TABLE IF NOT EXISTS extracted_document_fields (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_document_id INTEGER NOT NULL REFERENCES application_documents(id) ON DELETE CASCADE,
  raw_ocr_text TEXT,
  detected_document_type TEXT,
  applicant_name TEXT,
  certificate_number TEXT,
  issue_date DATE,
  expiry_date DATE,
  validity_status TEXT DEFAULT 'VALIDITY_UNCLEAR',
  annual_income REAL,
  caste_category TEXT,
  institution_name TEXT,
  register_number TEXT,
  academic_year TEXT,
  percentage REAL,
  cgpa REAL,
  sgpa REAL,
  total_marks REAL,
  max_marks REAL,
  pass_status TEXT,
  bank_account_no TEXT,
  bank_ifsc TEXT,
  qr_signature_present INTEGER DEFAULT 0,
  qr_data TEXT,
  authenticity_status TEXT DEFAULT 'NOT_INDEPENDENTLY_VERIFIED',
  extraction_confidence REAL DEFAULT 0.00,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_extracted_appdoc ON extracted_document_fields(application_document_id);

-- 12. Verification Results
CREATE TABLE IF NOT EXISTS verification_results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_document_id INTEGER NOT NULL REFERENCES application_documents(id) ON DELETE CASCADE,
  overall_status TEXT NOT NULL,
  doc_type_match INTEGER DEFAULT 1,
  name_match_score REAL DEFAULT 0.00,
  name_match_passed INTEGER DEFAULT 1,
  dob_match_passed INTEGER DEFAULT 1,
  register_no_match_passed INTEGER DEFAULT 1,
  institution_match_passed INTEGER DEFAULT 1,
  academic_year_match_passed INTEGER DEFAULT 1,
  income_criteria_passed INTEGER DEFAULT 1,
  marks_criteria_passed INTEGER DEFAULT 1,
  validity_check_passed INTEGER DEFAULT 1,
  issues_json TEXT,
  checks_summary_json TEXT,
  reviewed_by_admin_id INTEGER REFERENCES admins(id),
  verified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_verif_appdoc ON verification_results(application_document_id);
CREATE INDEX IF NOT EXISTS idx_verif_status ON verification_results(overall_status);

-- 13. Manual Reviews
CREATE TABLE IF NOT EXISTS manual_reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_document_id INTEGER NOT NULL REFERENCES application_documents(id) ON DELETE CASCADE,
  admin_id INTEGER REFERENCES admins(id),
  status TEXT NOT NULL DEFAULT 'PENDING',
  reason_for_review TEXT NOT NULL,
  admin_notes TEXT,
  resolution_date TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_review_status ON manual_reviews(status);

-- 14. Notifications
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  message TEXT NOT NULL,
  type TEXT NOT NULL,
  action_url TEXT,
  is_read INTEGER DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, is_read);

-- 15. Deadline Reminders
CREATE TABLE IF NOT EXISTS deadline_reminders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  scholarship_id INTEGER NOT NULL REFERENCES scholarships(id) ON DELETE CASCADE,
  reminder_type TEXT NOT NULL,
  target_date DATE NOT NULL,
  is_sent INTEGER DEFAULT 0,
  sent_at TIMESTAMP,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_deadline_user ON deadline_reminders(user_id);
CREATE INDEX IF NOT EXISTS idx_deadline_scholarship ON deadline_reminders(scholarship_id);

-- 16. Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  ip_address TEXT,
  user_agent TEXT,
  details_json TEXT,
  timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_logs(action);
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_logs(timestamp);
