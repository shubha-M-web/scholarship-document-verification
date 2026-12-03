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

for table in ["student_profiles", "education_details"]:
    print("\n" + "=" * 50)
    print("TABLE:", table)
    print("=" * 50)
    cursor.execute(f"DESCRIBE {table}")
    for row in cursor.fetchall():
        print(row[0], "-", row[1])

cursor.close()
conn.close()
