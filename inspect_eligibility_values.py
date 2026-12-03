import mysql.connector
from config import Config

conn = mysql.connector.connect(
    host=Config.MYSQL_HOST,
    port=Config.MYSQL_PORT,
    user=Config.MYSQL_USER,
    password=Config.MYSQL_PASSWORD,
    database=Config.MYSQL_DB
)
cursor = conn.cursor()

for label, sql in [
    ("EDUCATION LEVELS", "SELECT DISTINCT education_level FROM education_details"),
    ("GRADING TYPES", "SELECT DISTINCT grading_type FROM education_details"),
    ("ALLOWED COURSE RULES", """
        SELECT scholarship_id, allowed_courses_branches
        FROM eligibility_rules
        WHERE allowed_courses_branches IS NOT NULL
          AND TRIM(allowed_courses_branches) != ''
    """)
]:
    print("\n" + "=" * 55)
    print(label)
    print("=" * 55)
    cursor.execute(sql)
    for row in cursor.fetchall():
        print(row)

cursor.close()
conn.close()
