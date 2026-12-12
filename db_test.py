import mysql.connector
from dotenv import load_dotenv
import os

load_dotenv(override=True)

try:
    connection = mysql.connector.connect(
        host="127.0.0.1",
        port=3306,
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE")
    )

    print("MYSQL CONNECTION SUCCESSFUL!")

    connection.close()

except mysql.connector.Error as error:
    print("MYSQL ERROR:", error)