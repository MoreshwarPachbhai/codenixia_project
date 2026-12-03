import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = os.getenv("DATABASE_PATH") or str(BASE_DIR / "app" / "data" / "assistant.db")


def get_db_connection():
    """Returns a connection to the SQLite database with row factory enabled."""
    db_dir = os.path.dirname(DB_FILE)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_FILE, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(cursor, table: str, column: str, definition: str):
    """Safely adds a column to an existing SQLite table if missing."""
    cursor.execute(f"PRAGMA table_info({table})")
    existing = {row["name"] for row in cursor.fetchall()}
    if column not in existing:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db():
    """Initializes SQLite tables for leads, chat logs, and email delivery logs."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()

        # Leads table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT,
                interest TEXT NOT NULL,
                message TEXT,
                created_at TEXT NOT NULL,
                email_status TEXT DEFAULT 'pending',
                email_error TEXT,
                confirmation_status TEXT DEFAULT 'pending'
            )
        """)

        # Migrate existing leads table if created before email_error / confirmation_status existed
        _ensure_column(cursor, "leads", "email_error", "TEXT")
        _ensure_column(cursor, "leads", "confirmation_status", "TEXT DEFAULT 'pending'")

        # Chat logs table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chat_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                user_message TEXT NOT NULL,
                bot_reply TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        # Email delivery logs table (tracks admin notifications, student confirmations, and test emails)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS email_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lead_id INTEGER,
                email_type TEXT NOT NULL,
                recipient TEXT NOT NULL,
                subject TEXT NOT NULL,
                body_preview TEXT,
                status TEXT NOT NULL,
                error_message TEXT,
                provider TEXT NOT NULL,
                eml_path TEXT,
                created_at TEXT NOT NULL
            )
        """)

        conn.commit()
    finally:
        conn.close()
