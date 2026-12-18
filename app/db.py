"""SQLite storage for appointments. No external database needed for the demo."""
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("APPOINTMENTS_DB", Path(__file__).resolve().parent.parent / "appointments.db"))


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                service TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                phone TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'confirmed',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )


def create_appointment(name: str, service: str, date: str, time: str, phone: str) -> dict:
    init_db()
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO appointments (name, service, date, time, phone) VALUES (?, ?, ?, ?, ?)",
            (name, service, date, time, phone),
        )
        row = conn.execute("SELECT * FROM appointments WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_appointments() -> list[dict]:
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM appointments WHERE status = 'confirmed' ORDER BY date, time"
        ).fetchall()
    return [dict(r) for r in rows]


def cancel_appointment(phone: str) -> dict | None:
    """Cancel the most recent confirmed appointment for a phone number."""
    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM appointments WHERE phone = ? AND status = 'confirmed' ORDER BY id DESC LIMIT 1",
            (phone,),
        ).fetchone()
        if row is None:
            return None
        conn.execute("UPDATE appointments SET status = 'cancelled' WHERE id = ?", (row["id"],))
    return dict(row)


def slot_taken(date: str, time: str) -> bool:
    init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT id FROM appointments WHERE date = ? AND time = ? AND status = 'confirmed'",
            (date, time),
        ).fetchone()
    return row is not None
