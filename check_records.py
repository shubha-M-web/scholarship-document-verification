
import mysql.connector
from config import Config

c = mysql.connector.connect(
    host=Config.MYSQL_HOST,
    port=Config.MYSQL_PORT,
    user=Config.MYSQL_USER,
    password=Config.MYSQL_PASSWORD,
    database=Config.MYSQL_DB
)

q = c.cursor()

q.execute("""
    SELECT
        s.id,
        s.code,
        s.name,
        e.min_percentage,
        e.min_cgpa,
        e.max_annual_income,
        e.allowed_education_levels
    FROM scholarships s
    LEFT JOIN eligibility_rules e
        ON s.id = e.scholarship_id
    ORDER BY s.id
""")

for row in q.fetchall():
    print("\n------------------------------")
    print("ID:", row[0])
    print("Code:", row[1])
    print("Name:", row[2])
    print("Minimum Percentage:", row[3])
    print("Minimum CGPA:", row[4])
    print("Maximum Income:", row[5])
    print("Education Levels:", row[6])

c.close()
