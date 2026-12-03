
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

for table in ["scholarships", "eligibility_rules"]:
    print("\n==========", table, "==========")
    q.execute("SHOW COLUMNS FROM " + table)

    for column in q.fetchall():
        print(column[0], "-", column[1])

c.close()
