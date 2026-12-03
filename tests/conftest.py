import sys
from pathlib import Path
import pytest

ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.database import init_db


@pytest.fixture(autouse=True)
def isolated_test_db_and_outbox(monkeypatch, tmp_path):
    """Prevents tests from mutating the live assistant.db, Neon DB, or outbox directory."""
    db_path = tmp_path / "pytest_assistant.db"
    outbox_path = tmp_path / "outbox"
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr("app.database.DB_FILE", str(db_path))
    monkeypatch.setattr("app.services.email_service.OUTBOX_DIR", outbox_path)
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "smtp")
    init_db()
    yield
