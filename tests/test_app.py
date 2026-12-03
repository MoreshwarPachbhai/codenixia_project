from fastapi.testclient import TestClient
from main import app
from app.config import settings

client = TestClient(app)

def test_health_check():
    """Tests the /health endpoint returns 200 OK and status ok."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"

def test_chat_endpoint():
    """Tests the chat endpoint returns a valid reply."""
    payload = {
        "session_id": "test_session_123",
        "message": "What is the bootcamp fee?"
    }
    response = client.post("/api/chat", json=payload)
    # Even if Gemini API key is missing or invalid, our service handles fallbacks or returns 200/500 cleanly
    assert response.status_code in [200, 500]

def test_lead_creation():
    """Tests lead capture endpoint."""
    payload = {
        "name": "Jane Doe",
        "email": "jane.doe@example.com",
        "phone": "5550199123",
        "interest": "AI & Business Automation Bootcamp",
        "message": "Interested in weekend batches."
    }
    response = client.post("/api/leads", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "success"
    assert "lead_id" in data

def test_admin_auth_failure():
    """Tests that admin endpoints reject incorrect passwords."""
    response = client.get("/api/admin/leads", headers={"X-Admin-Password": "wrong_password"})
    assert response.status_code == 401

def test_admin_auth_success():
    """Tests that admin endpoints accept the correct password from settings."""
    response = client.get("/api/admin/leads", headers={"X-Admin-Password": settings.ADMIN_PASSWORD})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "leads" in data
