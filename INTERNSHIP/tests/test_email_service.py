import pytest
from app.services.email_service import send_lead_notification_email
from app.database import init_db, get_db_connection


def test_email_service_skipped_when_unconfigured(monkeypatch, tmp_path):
    db_path = tmp_path / "test_assistant.db"
    monkeypatch.setattr("app.database.DB_FILE", str(db_path))
    init_db()
    
    # Insert a dummy lead
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO leads (name, email, phone, interest, message, created_at, email_status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, ("Alice", "alice@example.com", "123456", "AI Course", "Hello", "2026-12-02 00:00:00", "pending"))
    lead_id = cursor.lastrowid
    conn.commit()
    conn.close()

    # Unconfigured SMTP
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USER", "your_email@gmail.com")

    send_lead_notification_email(lead_id, "Alice", "alice@example.com", "123456", "AI Course", "Hello")

    # Verify status updated to skipped_no_config
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT email_status FROM leads WHERE id = ?", (lead_id,))
    row = cursor.fetchone()
    conn.close()

    assert row["email_status"] == "skipped_no_config"
