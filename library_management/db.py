import mysql.connector

def get_db_connection():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="@Karan07",
        database="library_db"
    )
    return conn