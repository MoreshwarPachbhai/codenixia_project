from fastapi.testclient import TestClient
from main import app
from app.database import init_db, get_db_connection

client = TestClient(app)


def test_admin_verify_unauthorized():
    response = client.post("/api/admin/verify", headers={"X-Admin-Password": "wrong"})
    assert response.status_code == 401


def test_admin_verify_success(monkeypatch):
    monkeypatch.setattr("app.routes.admin.settings.ADMIN_PASSWORD", "secret123")
    response = client.post("/api/admin/verify", headers={"X-Admin-Password": "secret123"})
    assert response.status_code == 200
    assert response.json()["status"] == "success"


def test_admin_get_leads_and_chats(monkeypatch, tmp_path):
    db_path = tmp_path / "test_assistant.db"
    monkeypatch.setattr("app.database.DB_FILE", str(db_path))
    monkeypatch.setattr("app.routes.admin.settings.ADMIN_PASSWORD", "secret123")
    init_db()

    # Seed lead & chat log
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO leads (name, email, phone, interest, message, created_at, email_status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, ("Bob", "bob@example.com", "111", "Data Science", "Hi", "2026-12-02 00:00:00", "sent"))
    cursor.execute("""
        INSERT INTO chat_logs (session_id, user_message, bot_reply, created_at)
        VALUES (?, ?, ?, ?)
    """, ("sess-1", "Hello bot", "Hello human", "2026-12-02 00:00:00"))
    conn.commit()
    conn.close()

    # Fetch leads
    res_leads = client.get("/api/admin/leads", headers={"X-Admin-Password": "secret123"})
    assert res_leads.status_code == 200
    assert res_leads.json()["count"] == 1

    # Fetch chats
    res_chats = client.get("/api/admin/chats", headers={"X-Admin-Password": "secret123"})
    assert res_chats.status_code == 200
    assert res_chats.json()["count"] == 1
