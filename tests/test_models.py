import pytest
from pydantic import ValidationError
from app.models import LeadCreateRequest, ChatRequest, AdminLoginRequest


def test_lead_create_request_valid():
    lead = LeadCreateRequest(
        name="John Doe",
        email="john@example.com",
        phone="1234567890",
        interest="AI Development",
        message="Hello",
    )
    assert lead.name == "John Doe"
    assert lead.email == "john@example.com"


def test_lead_create_request_invalid_email():
    with pytest.raises(ValidationError):
        LeadCreateRequest(
            name="John Doe",
            email="invalid-email",
            interest="AI Development",
        )


def test_chat_request_valid():
    chat = ChatRequest(session_id="session-1", message="Hi")
    assert chat.session_id == "session-1"


def test_admin_login_request():
    login = AdminLoginRequest(password="secret")
    assert login.password == "secret"
