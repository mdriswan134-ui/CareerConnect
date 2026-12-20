import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def get_db_connection():

    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST", "172.31.28.135"),
        user=os.getenv("DB_USER", "Careeruser"),
        password=os.getenv("DB_PASSWORD", "Career@2026"),
        database=os.getenv("DB_NAME", "careerconnect"),
        port=int(os.getenv("DB_PORT", "3306")),
        connection_timeout=10,
        autocommit=False
    )

    return connection
