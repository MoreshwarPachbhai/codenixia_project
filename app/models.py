from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


class LeadCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=40)
    interest: str = Field(..., min_length=2, max_length=150)
    message: Optional[str] = Field(None, max_length=1000)

    @field_validator("name", "interest")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not cleaned.isdigit() or len(cleaned) != 10:
            raise ValueError("Phone number must be exactly 10 digits (numbers only).")
        return cleaned

    @field_validator("message")
    @classmethod
    def normalize_optional_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)
    message: str = Field(..., min_length=1, max_length=2000)

    @field_validator("session_id", "message")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace only.")
        return cleaned


class AdminLoginRequest(BaseModel):
    password: str


class TestEmailRequest(BaseModel):
    recipient: Optional[EmailStr] = None


class EmailConfigUpdateRequest(BaseModel):
    email_mode: Optional[Literal["auto", "smtp", "brevo", "resend", "webhook", "outbox"]] = None
    smtp_server: Optional[str] = Field(None, max_length=255)
    smtp_port: Optional[int] = Field(None, ge=1, le=65535)
    smtp_user: Optional[str] = Field(None, max_length=255)
    smtp_password: Optional[str] = Field(None, max_length=255)
    smtp_from_email: Optional[str] = Field(None, max_length=255)
    smtp_from_name: Optional[str] = Field(None, max_length=120)
    smtp_use_tls: Optional[bool] = None
    admin_email: Optional[EmailStr] = None
    send_confirmation_email: Optional[bool] = None
    brevo_api_key: Optional[str] = Field(None, max_length=255)
    resend_api_key: Optional[str] = Field(None, max_length=255)
    email_webhook_url: Optional[str] = Field(None, max_length=500)
    email_webhook_secret: Optional[str] = Field(None, max_length=255)
    persist_to_env: bool = False
