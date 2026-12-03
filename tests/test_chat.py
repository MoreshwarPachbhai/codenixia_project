from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_chat_endpoint(monkeypatch):
    monkeypatch.setattr("app.services.llm_service.settings.GEMINI_API_KEY", "")
    response = client.post("/api/chat", json={"session_id": "test-session-1", "message": "Hello"})
    assert response.status_code == 200
    data = response.json()
    assert data["session_id"] == "test-session-1"
    assert data["user_message"] == "Hello"
    assert "Gemini API key is not configured" in data["bot_reply"]
