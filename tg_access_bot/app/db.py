from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = os.getenv("DB_PATH", "./data/app.db")


def ensure_db() -> None:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_consents (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                consent INTEGER NOT NULL DEFAULT 0,
                consent_at TEXT,
                last_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


@contextmanager
def get_conn():
    ensure_db()
    conn = sqlite3.connect(DB_PATH)
    try:
        yield conn
    finally:
        conn.close()


def upsert_user(user_id: int, username: str | None, first_name: str | None) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO user_consents (user_id, username, first_name, last_seen_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                username=excluded.username,
                first_name=excluded.first_name,
                last_seen_at=CURRENT_TIMESTAMP
            """,
            (user_id, username, first_name),
        )
        conn.commit()


def set_consent(user_id: int, consent: bool) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE user_consents
            SET consent = ?, consent_at = CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP ELSE consent_at END,
                last_seen_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
            """,
            (1 if consent else 0, 1 if consent else 0, user_id),
        )
        conn.commit()


def get_stats() -> dict[str, int]:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM user_consents").fetchone()[0]
        consented = conn.execute("SELECT COUNT(*) FROM user_consents WHERE consent = 1").fetchone()[0]
        return {"total": total, "consented": consented}
