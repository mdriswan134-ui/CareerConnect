import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def get_db_connection():

    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "job_portal"),
        port=int(os.getenv("DB_PORT", "3306")),
        connection_timeout=10,
        autocommit=False
    )

    return connection