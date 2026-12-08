import sqlite3
from pathlib import Path

DATABASE = Path(__file__).resolve().parent / "lighting.db"


def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def create_database(admin_username: str = None, admin_password_hash: str = None):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sensor_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            light_level REAL NOT NULL,
            motion_detected BOOLEAN NOT NULL,
            room_status TEXT DEFAULT 'Monitored',
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    columns = [row["name"] for row in cursor.execute("PRAGMA table_info(sensor_readings)")]
    if "room_status" not in columns:
        cursor.execute("ALTER TABLE sensor_readings ADD COLUMN room_status TEXT DEFAULT 'Monitored'")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lighting_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            power BOOLEAN NOT NULL,
            brightness INTEGER NOT NULL,
            colour TEXT NOT NULL,
            auto_mode BOOLEAN NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        INSERT OR IGNORE INTO lighting_state (id, power, brightness, colour, auto_mode)
        VALUES (1, 1, 75, 'purple', 1)
    """)

    if admin_username and admin_password_hash:
        existing = cursor.execute(
            "SELECT id, password_hash FROM users WHERE lower(username) = lower(?)",
            (admin_username,),
        ).fetchone()
        if not existing:
            cursor.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (admin_username, admin_password_hash),
            )
        elif not str(existing["password_hash"]).startswith("$argon2"):
            cursor.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (admin_password_hash, existing["id"]),
            )

    conn.commit()
    conn.close()


def get_user_by_username(username: str) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT id, username, password_hash FROM users WHERE lower(username) = lower(?)",
        (username,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT id, username FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def save_reading(light_level: float, motion_detected: bool, room_status: str = "Monitored"):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO sensor_readings (light_level, motion_detected, room_status)
        VALUES (?, ?, ?)
        """,
        (light_level, int(bool(motion_detected)), room_status),
    )
    conn.commit()
    conn.close()


def get_readings(limit: int = 10):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, light_level, motion_detected, room_status, timestamp "
        "FROM sensor_readings ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [
        {
            "id": r["id"],
            "light_level": r["light_level"],
            "motion_detected": bool(r["motion_detected"]),
            "room_status": r["room_status"],
            "timestamp": r["timestamp"],
        }
        for r in rows
    ]


def get_latest_reading():
    readings = get_readings(limit=1)
    if readings:
        return readings[0]
    return {
        "id": None,
        "light_level": 350.0,
        "motion_detected": False,
        "room_status": "Waiting for sensor data",
        "timestamp": None,
    }


def get_lighting_state():
    conn = get_connection()
    row = conn.execute("SELECT * FROM lighting_state WHERE id = 1").fetchone()
    conn.close()
    if not row:
        return {"power": True, "brightness": 75, "colour": "purple", "auto_mode": True}
    return {
        "power": bool(row["power"]),
        "brightness": row["brightness"],
        "colour": row["colour"],
        "auto_mode": bool(row["auto_mode"]),
    }


def update_lighting_state(power=None, brightness=None, colour=None, auto_mode=None):
    current = get_lighting_state()
    new_power = current["power"] if power is None else bool(power)
    new_brightness = current["brightness"] if brightness is None else int(brightness)
    new_colour = current["colour"] if colour is None else str(colour)
    new_auto = current["auto_mode"] if auto_mode is None else bool(auto_mode)

    conn = get_connection()
    conn.execute(
        """
        UPDATE lighting_state
        SET power = ?, brightness = ?, colour = ?, auto_mode = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = 1
        """,
        (int(new_power), new_brightness, new_colour, int(new_auto)),
    )
    conn.commit()
    conn.close()
    return get_lighting_state()