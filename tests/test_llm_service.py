import pytest
from app.services.llm_service import load_business_info, generate_bot_response


def test_load_business_info():
    content = load_business_info()
    assert "Codenixia" in content
    assert "AI & Business Automation Bootcamp" in content


def test_generate_bot_response_no_key(monkeypatch):
    monkeypatch.setattr("app.services.llm_service.settings.GEMINI_API_KEY", "")
    reply = generate_bot_response("What courses do you offer?")
    assert "Gemini API key is not configured" in reply
