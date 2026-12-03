"""
Audit logging service for tracking security events, application submissions, and document checks.
"""
import json
from flask import request, session
from database import execute_db

def log_audit(action: str, resource_type: str, resource_id: str = None, details: dict = None, user_id: int = None):
    try:
        if user_id is None:
            user_id = session.get("user_id")
            
        ip_addr = request.remote_addr if request else "127.0.0.1"
        user_agent = request.headers.get("User-Agent", "System") if request else "System"
        details_str = json.dumps(details, default=str) if details else None
        
        execute_db("""
            INSERT INTO audit_logs (user_id, action, resource_type, resource_id, ip_address, user_agent, details_json)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (user_id, action, resource_type, str(resource_id) if resource_id else None, ip_addr, user_agent[:250], details_str))
    except Exception as e:
        # Prevent logging errors from crashing the main request flow
        print(f"[AUDIT LOG ERROR] Failed to write audit log: {e}")
