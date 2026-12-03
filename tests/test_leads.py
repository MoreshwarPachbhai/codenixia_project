from fastapi.testclient import TestClient
from main import app
from app.database import init_db, get_db_connection

client = TestClient(app)


def test_create_lead(monkeypatch, tmp_path):
    db_path = tmp_path / "test_assistant.db"
    monkeypatch.setattr("app.database.DB_FILE", str(db_path))
    init_db()

    payload = {
        "name": "Jane Doe",
        "email": "jane@example.com",
        "phone": "9876543210",
        "interest": "AI & Business Automation Bootcamp",
        "message": "I want to join!",
    }

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "success"
    assert "lead_id" in data

    # Verify in DB
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM leads WHERE id = ?", (data["lead_id"],))
    row = cursor.fetchone()
    conn.close()

    assert row["name"] == "Jane Doe"
    assert row["email"] == "jane@example.com"
    assert row["interest"] == "AI & Business Automation Bootcamp"
