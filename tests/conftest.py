import pytest
from app.database import init_db


@pytest.fixture(autouse=True)
def isolated_test_db_and_outbox(monkeypatch, tmp_path):
    """Prevents tests from mutating the live assistant.db or outbox directory."""
    db_path = tmp_path / "pytest_assistant.db"
    outbox_path = tmp_path / "outbox"
    monkeypatch.setattr("app.database.DB_FILE", str(db_path))
    monkeypatch.setattr("app.services.email_service.OUTBOX_DIR", outbox_path)
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "smtp")
    init_db()
    yield
