import sqlite3
from pathlib import Path

DATABASE = Path(__file__).resolve().parent / "lighting.db"


def create_database():
    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sensor_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            light_level REAL,
            motion_detected BOOLEAN,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.commit()
    connection.close()

def get_readings():
    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM sensor_readings ORDER BY id DESC")
    readings = cursor.fetchall()

    connection.close()
    return readings


def save_reading(light_level, motion_detected):
    connection = sqlite3.connect(DATABASE)
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO sensor_readings (light_level, motion_detected)
        VALUES (?, ?)
    """, (light_level, motion_detected))

    connection.commit()
    connection.close()



