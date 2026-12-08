import hashlib
import hmac
import secrets
import sqlite3
from pathlib import Path

DATABASE = Path(__file__).resolve().parent / "lighting.db"


def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str, salt: str = None) -> str:
    """Hash password at rest using PBKDF2-HMAC-SHA256 + 16-byte random salt."""
    if salt is None:
        salt = secrets.token_hex(16)
    derived_key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    )
    return f"{salt}${derived_key.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Constant-time password verification."""
    if "$" not in stored_hash:
        return False
    salt, _ = stored_hash.split("$", 1)
    expected_hash = hash_password(plain_password, salt)
    return hmac.compare_digest(expected_hash, stored_hash)


def create_database(admin_username: str = None, admin_password: str = None):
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

    if admin_username and admin_password:
        existing = cursor.execute(
            "SELECT id FROM users WHERE username = ?", (admin_username,)
        ).fetchone()
        if not existing:
            cursor.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (admin_username, hash_password(admin_password)),
            )

    conn.commit()
    conn.close()


def authenticate_user(username: str, password: str) -> bool:
    conn = get_connection()
    row = conn.execute(
        "SELECT password_hash FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    if not row:
        return False
    return verify_password(password, row["password_hash"])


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