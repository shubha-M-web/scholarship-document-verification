"""
Deadline Tracking & In-App Notification Service.
Manages automated alerts for:
- Discovery of new matching opportunities
- Application opening
- Closing milestones: 15 days, 7 days, 3 days, 1 day prior
- Document verification updates and manual review notifications
"""
from datetime import date, timedelta
from database import query_db, execute_db

def create_notification(user_id: int, title: str, message: str, notif_type: str, action_url: str = None) -> int:
    """Inserts an instant in-app notification for a user."""
    return execute_db("""
        INSERT INTO notifications (user_id, title, message, type, action_url, is_read)
        VALUES (%s, %s, %s, %s, %s, 0)
    """, (user_id, title, message, notif_type, action_url))

def trigger_verification_notifications(user_id: int, doc_type: str, verification_result: dict, app_id: int):
    """Dispatches targeted notifications based on upload verification outcome."""
    status = verification_result.get("overall_status")
    issues = verification_result.get("issues", [])
    doc_title = doc_type.replace('_', ' ').title()
    app_url = f"/apply/{app_id}"

    if status == "VERIFIED":
        create_notification(
            user_id=user_id,
            title=f"✅ {doc_title} Verified Successfully",
            message=f"Your {doc_title} has passed all real-time authenticity and profile consistency checks.",
            notif_type="VERIFICATION_SUCCESS",
            action_url=app_url
        )
    elif status == "MANUAL_REVIEW":
        warning_msgs = [i['message'] for i in issues if i.get('severity') == 'WARNING']
        detail = " ".join(warning_msgs) if warning_msgs else "Document flagged for manual review."
        create_notification(
            user_id=user_id,
            title=f"⏳ {doc_title} Sent for Manual Review",
            message=f"{doc_title} requires administrative review: {detail}",
            notif_type="MANUAL_REVIEW",
            action_url=app_url
        )
    elif status == "REJECTED":
        error_msgs = [i['message'] for i in issues if i.get('severity') == 'ERROR']
        first_err = error_msgs[0] if error_msgs else "Verification failed."
        create_notification(
            user_id=user_id,
            title=f"❌ {doc_title} Verification Failed",
            message=f"Action required: {first_err} Please upload a replacement document.",
            notif_type="VERIFICATION_FAILED",
            action_url=app_url
        )

def process_upcoming_deadlines():
    """
    Scans active scholarships and generates deadline alerts at 15d, 7d, 3d, and 1d intervals
    for all students with active drafts or eligible profiles.
    """
    today = date.today()
    reminders_created = 0

    intervals = [
        (15, "15_DAYS", "15 days"),
        (7, "7_DAYS", "7 days"),
        (3, "3_DAYS", "3 days"),
        (1, "1_DAY", "24 hours (Tomorrow)"),
    ]

    for days_ahead, reminder_key, label in intervals:
        target_close_date = today + timedelta(days=days_ahead)
        
        # Find scholarships closing on target_close_date
        scholarships = query_db("""
            SELECT id, name, closing_date, provider 
            FROM scholarships 
            WHERE is_active = 1 AND closing_date = %s
        """, (target_close_date,))

        for s in scholarships:
            # Notify applicants who have a draft application or saved profile
            students = query_db("""
                SELECT DISTINCT u.id as user_id 
                FROM users u
                JOIN student_profiles sp ON u.id = sp.user_id
                WHERE u.role = 'student' AND u.is_active = 1
            """)

            for st in students:
                user_id = st["user_id"]
                # Check if reminder already created
                existing = query_db("""
                    SELECT id FROM deadline_reminders
                    WHERE user_id = %s AND scholarship_id = %s AND reminder_type = %s
                """, (user_id, s["id"], reminder_key), one=True)

                if not existing:
                    execute_db("""
                        INSERT INTO deadline_reminders (user_id, scholarship_id, reminder_type, target_date, is_sent, sent_at)
                        VALUES (%s, %s, %s, %s, 1, CURRENT_TIMESTAMP)
                    """, (user_id, s["id"], reminder_key, target_close_date))

                    create_notification(
                        user_id=user_id,
                        title=f"⏰ Deadline Alert: {s['name']}",
                        message=f"Application for '{s['name']}' closes in {label}! Complete and verify your documents now.",
                        notif_type="DEADLINE_ALERT",
                        action_url=f"/scholarships/{s['id']}"
                    )
                    reminders_created += 1

    return reminders_created
