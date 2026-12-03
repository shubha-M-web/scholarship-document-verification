"""
Configuration settings for Smart Scholarship Discovery & Real-Time Document Verification System.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-smart-scholarship-system-2026-supersecure")
    
    # Database configuration
    DB_TYPE = os.getenv("DB_TYPE", "mysql").lower()
    MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DB = os.getenv("MYSQL_DB", "scholarship_verification_db")
    
    _sqlite_env = os.getenv("SQLITE_DB_PATH", "storage/scholarship_system.db")
    SQLITE_DB_PATH = str(Path(_sqlite_env) if os.path.isabs(_sqlite_env) else (BASE_DIR / _sqlite_env))
    
    # File Storage
    _upload_env = os.getenv("UPLOAD_FOLDER", "storage/documents")
    UPLOAD_FOLDER = Path(_upload_env) if os.path.isabs(_upload_env) else (BASE_DIR / _upload_env)
    SAMPLE_FOLDER = BASE_DIR / "storage" / "samples"
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 16 * 1024 * 1024))  # 16 MB max
    ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}
    
    # Tesseract OCR path detection
    DEFAULT_TESSERACT_PATHS = [
        os.getenv("TESSERACT_CMD"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        r"C:\Users\shubh\AppData\Local\Programs\Tesseract-OCR\tesseract.exe",
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
    ]
    TESSERACT_CMD = None
    for p in DEFAULT_TESSERACT_PATHS:
        if p and os.path.exists(p):
            TESSERACT_CMD = p
            break
            
    # Session & Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = 86400  # 24 hours
    
    # Verification thresholds
    NAME_MATCH_THRESHOLD = 75.0  # Levenshtein / Token-set similarity %
    EXPIRING_SOON_DAYS = 30
    
    @classmethod
    def init_directories(cls):
        cls.UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
        cls.SAMPLE_FOLDER.mkdir(parents=True, exist_ok=True)
        (BASE_DIR / "storage").mkdir(parents=True, exist_ok=True)
