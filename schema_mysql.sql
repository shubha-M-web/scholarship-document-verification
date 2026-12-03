-- =====================================================================
-- SMART SCHOLARSHIP DISCOVERY & REAL-TIME DOCUMENT VERIFICATION SYSTEM
-- Production MySQL Schema
-- =====================================================================

CREATE DATABASE IF NOT EXISTS `scholarship_verification_db`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `scholarship_verification_db`;

SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS `audit_logs`;
DROP TABLE IF EXISTS `deadline_reminders`;
DROP TABLE IF EXISTS `manual_reviews`;
DROP TABLE IF EXISTS `notifications`;
DROP TABLE IF EXISTS `verification_results`;
DROP TABLE IF EXISTS `extracted_document_fields`;
DROP TABLE IF EXISTS `application_documents`;
DROP TABLE IF EXISTS `applications`;
DROP TABLE IF EXISTS `scholarship_document_requirements`;
DROP TABLE IF EXISTS `eligibility_rules`;
DROP TABLE IF EXISTS `scholarships`;
DROP TABLE IF EXISTS `scholarship_sources`;
DROP TABLE IF EXISTS `education_details`;
DROP TABLE IF EXISTS `student_profiles`;
DROP TABLE IF EXISTS `admins`;
DROP TABLE IF EXISTS `users`;

SET FOREIGN_KEY_CHECKS = 1;

-- 1. Users
CREATE TABLE `users` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `email` VARCHAR(191) NOT NULL UNIQUE,
  `password_hash` VARCHAR(255) NOT NULL,
  `role` ENUM('student', 'admin') NOT NULL DEFAULT 'student',
  `is_active` BOOLEAN NOT NULL DEFAULT TRUE,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX `idx_users_role` (`role`),
  INDEX `idx_users_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Admins
CREATE TABLE `admins` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL UNIQUE,
  `full_name` VARCHAR(150) NOT NULL,
  `department` VARCHAR(100) DEFAULT 'Scholarship Verification Cell',
  `permissions` TEXT,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `fk_admins_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Student Profiles
CREATE TABLE `student_profiles` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL UNIQUE,
  `full_name` VARCHAR(150) NOT NULL,
  `dob` DATE NOT NULL,
  `gender` VARCHAR(20) NOT NULL,
  `phone` VARCHAR(20) DEFAULT NULL,
  `aadhaar_last_four` VARCHAR(4) DEFAULT NULL,
  `state` VARCHAR(100) NOT NULL,
  `district` VARCHAR(100) NOT NULL,
  `address` TEXT,
  `pincode` VARCHAR(10) DEFAULT NULL,
  `category` VARCHAR(50) NOT NULL,
  `sub_caste` VARCHAR(100) DEFAULT NULL,
  `religion` VARCHAR(50) DEFAULT NULL,
  `is_minority` BOOLEAN DEFAULT FALSE,
  `is_pwd` BOOLEAN DEFAULT FALSE,
  `disability_type` VARCHAR(100) DEFAULT NULL,
  `disability_percentage` DECIMAL(5,2) DEFAULT NULL,
  `annual_family_income` DECIMAL(12,2) NOT NULL,
  `father_name` VARCHAR(150) DEFAULT NULL,
  `mother_name` VARCHAR(150) DEFAULT NULL,
  `guardian_occupation` VARCHAR(100) DEFAULT NULL,
  `bank_name` VARCHAR(100) DEFAULT NULL,
  `bank_account_no` VARCHAR(50) DEFAULT NULL,
  `bank_ifsc` VARCHAR(20) DEFAULT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX `idx_student_state_cat` (`state`, `category`),
  INDEX `idx_student_income` (`annual_family_income`),
  CONSTRAINT `fk_student_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Education Details
CREATE TABLE `education_details` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `student_profile_id` INT NOT NULL,
  `education_level` VARCHAR(50) NOT NULL,
  `institution_name` VARCHAR(255) NOT NULL,
  `institution_state` VARCHAR(100) DEFAULT NULL,
  `institution_district` VARCHAR(100) DEFAULT NULL,
  `board_or_university` VARCHAR(255) DEFAULT NULL,
  `course_name` VARCHAR(150) NOT NULL,
  `branch_or_specialization` VARCHAR(150) DEFAULT NULL,
  `academic_year` VARCHAR(20) NOT NULL,
  `current_year_or_sem` VARCHAR(50) NOT NULL,
  `grading_type` VARCHAR(20) NOT NULL,
  `score_value` DECIMAL(6,2) NOT NULL,
  `total_marks` DECIMAL(8,2) DEFAULT NULL,
  `max_marks` DECIMAL(8,2) DEFAULT NULL,
  `register_number` VARCHAR(100) NOT NULL,
  `is_current` BOOLEAN DEFAULT TRUE,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_edu_student` (`student_profile_id`),
  INDEX `idx_edu_reg_no` (`register_number`),
  INDEX `idx_edu_level` (`education_level`),
  CONSTRAINT `fk_edu_student` FOREIGN KEY (`student_profile_id`) REFERENCES `student_profiles` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Scholarship Sources
CREATE TABLE `scholarship_sources` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `name` VARCHAR(150) NOT NULL,
  `source_type` VARCHAR(50) NOT NULL,
  `base_url` VARCHAR(255) NOT NULL,
  `api_feed_endpoint` VARCHAR(255) DEFAULT NULL,
  `is_authorized` BOOLEAN DEFAULT TRUE,
  `last_synced_at` DATETIME DEFAULT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Scholarships
CREATE TABLE `scholarships` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `source_id` INT DEFAULT NULL,
  `name` VARCHAR(255) NOT NULL,
  `code` VARCHAR(100) UNIQUE NOT NULL,
  `provider` VARCHAR(200) NOT NULL,
  `description` TEXT,
  `category_type` VARCHAR(50) NOT NULL,
  `official_source` VARCHAR(255) NOT NULL,
  `official_url` VARCHAR(500) NOT NULL,
  `application_mode` VARCHAR(20) DEFAULT 'INTERNAL',
  `scholarship_amount` VARCHAR(100) NOT NULL,
  `opening_date` DATE NOT NULL,
  `closing_date` DATE NOT NULL,
  `is_verified_source` BOOLEAN DEFAULT TRUE,
  `verification_notes` TEXT,
  `is_active` BOOLEAN DEFAULT TRUE,
  `last_verified_at` DATETIME DEFAULT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_scholarship_code` (`code`),
  INDEX `idx_scholarship_dates` (`opening_date`, `closing_date`),
  CONSTRAINT `fk_scholarship_source` FOREIGN KEY (`source_id`) REFERENCES `scholarship_sources` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Eligibility Rules
CREATE TABLE `eligibility_rules` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `scholarship_id` INT NOT NULL,
  `min_percentage` DECIMAL(5,2) DEFAULT 0.00,
  `min_cgpa` DECIMAL(4,2) DEFAULT 0.00,
  `max_annual_income` DECIMAL(12,2) DEFAULT NULL,
  `allowed_education_levels` TEXT NOT NULL,
  `allowed_categories` TEXT NOT NULL,
  `allowed_states` TEXT NOT NULL,
  `allowed_gender` VARCHAR(20) DEFAULT 'ALL',
  `allowed_courses_branches` TEXT,
  `requires_pwd` BOOLEAN DEFAULT FALSE,
  `requires_minority` BOOLEAN DEFAULT FALSE,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_rule_scholarship` (`scholarship_id`),
  CONSTRAINT `fk_rule_scholarship` FOREIGN KEY (`scholarship_id`) REFERENCES `scholarships` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Scholarship Document Requirements
CREATE TABLE `scholarship_document_requirements` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `scholarship_id` INT NOT NULL,
  `document_type` VARCHAR(50) NOT NULL,
  `document_name` VARCHAR(150) NOT NULL,
  `is_mandatory` BOOLEAN DEFAULT TRUE,
  `condition_rule` VARCHAR(255) DEFAULT 'ALWAYS',
  `validity_requirement` VARCHAR(255) DEFAULT NULL,
  `instruction` TEXT,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_docreq_scholarship` (`scholarship_id`),
  INDEX `idx_docreq_type` (`document_type`),
  CONSTRAINT `fk_docreq_scholarship` FOREIGN KEY (`scholarship_id`) REFERENCES `scholarships` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Applications
CREATE TABLE `applications` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `application_number` VARCHAR(64) UNIQUE NOT NULL,
  `student_profile_id` INT NOT NULL,
  `scholarship_id` INT NOT NULL,
  `academic_year` VARCHAR(20) NOT NULL,
  `status` VARCHAR(50) NOT NULL DEFAULT 'DRAFT',
  `submission_mode` VARCHAR(30) DEFAULT 'INTERNAL',
  `submission_date` DATETIME DEFAULT NULL,
  `remarks` TEXT,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX `idx_app_student` (`student_profile_id`),
  INDEX `idx_app_scholarship` (`scholarship_id`),
  INDEX `idx_app_status` (`status`),
  CONSTRAINT `fk_app_student` FOREIGN KEY (`student_profile_id`) REFERENCES `student_profiles` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_app_scholarship` FOREIGN KEY (`scholarship_id`) REFERENCES `scholarships` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Application Documents
CREATE TABLE `application_documents` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `application_id` INT NOT NULL,
  `document_type` VARCHAR(50) NOT NULL,
  `original_filename` VARCHAR(255) NOT NULL,
  `stored_filename` VARCHAR(255) NOT NULL,
  `file_path` VARCHAR(500) NOT NULL,
  `file_size_bytes` INT NOT NULL,
  `mime_type` VARCHAR(100) NOT NULL,
  `upload_version` INT DEFAULT 1,
  `ocr_status` VARCHAR(50) DEFAULT 'PENDING',
  `verification_status` VARCHAR(50) DEFAULT 'UNVERIFIED',
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX `idx_appdoc_app` (`application_id`),
  INDEX `idx_appdoc_type` (`document_type`),
  CONSTRAINT `fk_appdoc_app` FOREIGN KEY (`application_id`) REFERENCES `applications` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Extracted Document Fields
CREATE TABLE `extracted_document_fields` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `application_document_id` INT NOT NULL,
  `raw_ocr_text` LONGTEXT,
  `detected_document_type` VARCHAR(50) DEFAULT NULL,
  `applicant_name` VARCHAR(150) DEFAULT NULL,
  `certificate_number` VARCHAR(100) DEFAULT NULL,
  `issue_date` DATE DEFAULT NULL,
  `expiry_date` DATE DEFAULT NULL,
  `validity_status` VARCHAR(50) DEFAULT 'VALIDITY_UNCLEAR',
  `annual_income` DECIMAL(12,2) DEFAULT NULL,
  `caste_category` VARCHAR(100) DEFAULT NULL,
  `institution_name` VARCHAR(255) DEFAULT NULL,
  `register_number` VARCHAR(100) DEFAULT NULL,
  `academic_year` VARCHAR(50) DEFAULT NULL,
  `percentage` DECIMAL(5,2) DEFAULT NULL,
  `cgpa` DECIMAL(4,2) DEFAULT NULL,
  `sgpa` DECIMAL(4,2) DEFAULT NULL,
  `total_marks` DECIMAL(8,2) DEFAULT NULL,
  `max_marks` DECIMAL(8,2) DEFAULT NULL,
  `pass_status` VARCHAR(20) DEFAULT NULL,
  `bank_account_no` VARCHAR(50) DEFAULT NULL,
  `bank_ifsc` VARCHAR(20) DEFAULT NULL,
  `qr_signature_present` BOOLEAN DEFAULT FALSE,
  `qr_data` TEXT DEFAULT NULL,
  `authenticity_status` VARCHAR(50) DEFAULT 'NOT_INDEPENDENTLY_VERIFIED',
  `extraction_confidence` DECIMAL(5,2) DEFAULT 0.00,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_extracted_appdoc` (`application_document_id`),
  CONSTRAINT `fk_extracted_appdoc` FOREIGN KEY (`application_document_id`) REFERENCES `application_documents` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Verification Results
CREATE TABLE `verification_results` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `application_document_id` INT NOT NULL,
  `overall_status` VARCHAR(50) NOT NULL,
  `doc_type_match` BOOLEAN DEFAULT TRUE,
  `name_match_score` DECIMAL(5,2) DEFAULT 0.00,
  `name_match_passed` BOOLEAN DEFAULT TRUE,
  `dob_match_passed` BOOLEAN DEFAULT TRUE,
  `register_no_match_passed` BOOLEAN DEFAULT TRUE,
  `institution_match_passed` BOOLEAN DEFAULT TRUE,
  `academic_year_match_passed` BOOLEAN DEFAULT TRUE,
  `income_criteria_passed` BOOLEAN DEFAULT TRUE,
  `marks_criteria_passed` BOOLEAN DEFAULT TRUE,
  `validity_check_passed` BOOLEAN DEFAULT TRUE,
  `issues_json` LONGTEXT,
  `checks_summary_json` LONGTEXT,
  `reviewed_by_admin_id` INT DEFAULT NULL,
  `verified_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_verif_appdoc` (`application_document_id`),
  INDEX `idx_verif_status` (`overall_status`),
  CONSTRAINT `fk_verif_appdoc` FOREIGN KEY (`application_document_id`) REFERENCES `application_documents` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_verif_admin` FOREIGN KEY (`reviewed_by_admin_id`) REFERENCES `admins` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. Manual Reviews
CREATE TABLE `manual_reviews` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `application_document_id` INT NOT NULL,
  `admin_id` INT DEFAULT NULL,
  `status` VARCHAR(50) NOT NULL DEFAULT 'PENDING',
  `reason_for_review` TEXT NOT NULL,
  `admin_notes` TEXT DEFAULT NULL,
  `resolution_date` DATETIME DEFAULT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_review_status` (`status`),
  CONSTRAINT `fk_review_appdoc` FOREIGN KEY (`application_document_id`) REFERENCES `application_documents` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_review_admin` FOREIGN KEY (`admin_id`) REFERENCES `admins` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. Notifications
CREATE TABLE `notifications` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL,
  `title` VARCHAR(200) NOT NULL,
  `message` TEXT NOT NULL,
  `type` VARCHAR(50) NOT NULL,
  `action_url` VARCHAR(255) DEFAULT NULL,
  `is_read` BOOLEAN DEFAULT FALSE,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_notif_user` (`user_id`, `is_read`),
  CONSTRAINT `fk_notif_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. Deadline Reminders
CREATE TABLE `deadline_reminders` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT NOT NULL,
  `scholarship_id` INT NOT NULL,
  `reminder_type` VARCHAR(50) NOT NULL,
  `target_date` DATE NOT NULL,
  `is_sent` BOOLEAN DEFAULT FALSE,
  `sent_at` DATETIME DEFAULT NULL,
  `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_deadline_user` (`user_id`),
  INDEX `idx_deadline_scholarship` (`scholarship_id`),
  CONSTRAINT `fk_dl_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_dl_scholarship` FOREIGN KEY (`scholarship_id`) REFERENCES `scholarships` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. Audit Logs
CREATE TABLE `audit_logs` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `user_id` INT DEFAULT NULL,
  `action` VARCHAR(100) NOT NULL,
  `resource_type` VARCHAR(50) NOT NULL,
  `resource_id` VARCHAR(50) DEFAULT NULL,
  `ip_address` VARCHAR(50) DEFAULT NULL,
  `user_agent` VARCHAR(255) DEFAULT NULL,
  `details_json` LONGTEXT DEFAULT NULL,
  `timestamp` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_audit_user` (`user_id`),
  INDEX `idx_audit_action` (`action`),
  INDEX `idx_audit_time` (`timestamp`),
  CONSTRAINT `fk_audit_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
