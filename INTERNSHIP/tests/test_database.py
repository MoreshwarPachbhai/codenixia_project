import os
import pytest
from app.database import get_db_connection, init_db, DB_FILE


def test_init_db(monkeypatch, tmp_path):
    db_path = tmp_path / "test_assistant.db"
    monkeypatch.setattr("app.database.DB_FILE", str(db_path))
    
    init_db()
    assert os.path.exists(db_path)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row["name"] for row in cursor.fetchall()]
    conn.close()
    
    assert "leads" in tables
    assert "chat_logs" in tables
