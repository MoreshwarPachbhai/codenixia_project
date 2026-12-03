import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE)


class Settings:
    PROJECT_NAME: str = os.getenv("PROJECT_NAME", "Codenixia AI Assistant")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "admin123")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    # Email / SMTP Configuration
    EMAIL_MODE: str = os.getenv("EMAIL_MODE", "smtp").strip().lower()  # "smtp" or "outbox"
    SMTP_SERVER: str = os.getenv("SMTP_SERVER", "smtp.gmail.com").strip()
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "your_email@gmail.com").strip()
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "your_email_password")
    SMTP_FROM_EMAIL: str = os.getenv("SMTP_FROM_EMAIL", "").strip()
    SMTP_FROM_NAME: str = os.getenv("SMTP_FROM_NAME", "Codenixia Admissions").strip()
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").strip().lower() in ("1", "true", "yes")
    ADMIN_EMAIL: str = os.getenv("ADMIN_EMAIL", "marvel16com@gmail.com").strip()
    SEND_CONFIRMATION_EMAIL: bool = os.getenv("SEND_CONFIRMATION_EMAIL", "true").strip().lower() in ("1", "true", "yes")


settings = Settings()
