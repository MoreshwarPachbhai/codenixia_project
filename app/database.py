import os
import re
import sqlite3
from pathlib import Path
from typing import Any, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = os.getenv("DATABASE_PATH") or str(BASE_DIR / "app" / "data" / "assistant.db")


def get_database_url() -> str:
    """Returns normalized PostgreSQL connection URL if DATABASE_URL is configured."""
    url = (os.getenv("DATABASE_URL") or "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    return url


def is_postgres_enabled() -> bool:
    url = get_database_url()
    return url.startswith("postgresql://")


def _convert_qmark_to_pyformat(sql: str) -> str:
    """Converts SQLite '?' placeholders to PostgreSQL '%s' outside single-quoted literals."""
    out: list[str] = []
    in_quote = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_quote and i + 1 < len(sql) and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_quote = not in_quote
        elif ch == "?" and not in_quote:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class _PgCursorWrapper:
    """Wraps a psycopg cursor to match sqlite3 cursor API (?, lastrowid, dict rows)."""

    def __init__(self, pg_cursor: Any):
        self._cursor = pg_cursor
        self.lastrowid: Optional[int] = None

    def execute(self, sql: str, params: Any = None):
        pg_sql = _convert_qmark_to_pyformat(sql).strip()
        is_insert = bool(re.match(r"^\s*INSERT\s+INTO\s+", pg_sql, flags=re.I))
        has_returning = bool(re.search(r"\bRETURNING\b", pg_sql, flags=re.I))

        if is_insert and not has_returning:
            pg_sql = pg_sql.rstrip(";") + " RETURNING id"

        if params is not None:
            self._cursor.execute(pg_sql, params)
        else:
            self._cursor.execute(pg_sql)

        if is_insert and not has_returning:
            row = self._cursor.fetchone()
            if row and "id" in row:
                self.lastrowid = row["id"]
        return self

    def fetchall(self):
        return self._cursor.fetchall()

    def fetchone(self):
        return self._cursor.fetchone()

    def close(self):
        self._cursor.close()


class _PgConnectionWrapper:
    """Wraps a psycopg connection to match sqlite3 connection lifecycle."""

    def __init__(self, pg_conn: Any):
        self._conn = pg_conn

    def cursor(self):
        return _PgCursorWrapper(self._conn.cursor())

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def _connect_postgres(url: str) -> _PgConnectionWrapper:
    import psycopg
    from psycopg.rows import dict_row

    conn = psycopg.connect(url, row_factory=dict_row, connect_timeout=10)
    return _PgConnectionWrapper(conn)


def get_db_connection():
    """
    Returns a database connection:
    - PostgreSQL (Neon) when DATABASE_URL is set.
    - Local SQLite otherwise.
    """
    pg_url = get_database_url()
    if pg_url.startswith("postgresql://"):
        return _connect_postgres(pg_url)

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


def _init_postgres_schema(cursor) -> None:
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id SERIAL PRIMARY KEY,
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
    cursor.execute("ALTER TABLE leads ADD COLUMN IF NOT EXISTS email_error TEXT")
    cursor.execute(
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS confirmation_status TEXT DEFAULT 'pending'"
    )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_logs (
            id SERIAL PRIMARY KEY,
            session_id TEXT NOT NULL,
            user_message TEXT NOT NULL,
            bot_reply TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS email_logs (
            id SERIAL PRIMARY KEY,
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


def _init_sqlite_schema(cursor) -> None:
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
    _ensure_column(cursor, "leads", "email_error", "TEXT")
    _ensure_column(cursor, "leads", "confirmation_status", "TEXT DEFAULT 'pending'")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            user_message TEXT NOT NULL,
            bot_reply TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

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


def init_db():
    """Initializes database tables for leads, chat logs, and email delivery logs."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        if is_postgres_enabled():
            _init_postgres_schema(cursor)
        else:
            _init_sqlite_schema(cursor)
        conn.commit()
    finally:
        conn.close()
