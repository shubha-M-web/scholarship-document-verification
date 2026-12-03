
import mysql.connector
from config import Config

try:
    c = mysql.connector.connect(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DB
    )

    print("DATABASE CONNECTED SUCCESSFULLY")

    q = c.cursor()
    q.execute("SHOW TABLES")

    print("\nDATABASE TABLES:")
    for table in q.fetchall():
        print(table[0])

    c.close()

except Exception as e:
    print("DATABASE ERROR:", e)
