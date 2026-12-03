import os
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from main import app
from app.database import get_db_connection
from app.models import ChatRequest, LeadCreateRequest
from app.services.email_service import (
    get_email_service_status,
    send_lead_notification_email,
    send_test_email,
)

client = TestClient(app)


def test_email_outbox_mode_creates_eml_and_logs(monkeypatch, tmp_path):
    outbox_dir = tmp_path / "outbox"
    monkeypatch.setattr("app.services.email_service.OUTBOX_DIR", outbox_dir)
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "outbox")
    monkeypatch.setattr("app.services.email_service.settings.ADMIN_EMAIL", "admissions@codenixia.com")
    monkeypatch.setattr("app.services.email_service.settings.SEND_CONFIRMATION_EMAIL", True)

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO leads (name, email, phone, interest, message, created_at, email_status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        ("Sam Lee", "sam@example.com", "555-0100", "DevOps & CI/CD Engineering", "Need weekend batch", "2026-12-03 10:00:00", "pending"),
    )
    lead_id = cursor.lastrowid
    conn.commit()
    conn.close()

    res = send_lead_notification_email(
        lead_id, "Sam Lee", "sam@example.com", "555-0100", "DevOps & CI/CD Engineering", "Need weekend batch"
    )
    assert res["ok"] is True
    assert res["status"] == "sent_outbox"
    assert res["confirmation_status"] == "sent_outbox"

    eml_files = list(outbox_dir.glob("*.eml"))
    assert len(eml_files) == 2  # admin notification + student confirmation

    conn = get_db_connection()
    lead = conn.execute("SELECT email_status, confirmation_status FROM leads WHERE id = ?", (lead_id,)).fetchone()
    logs = conn.execute("SELECT email_type, status FROM email_logs WHERE lead_id = ?", (lead_id,)).fetchall()
    conn.close()

    assert lead["email_status"] == "sent_outbox"
    assert lead["confirmation_status"] == "sent_outbox"
    assert len(logs) == 2


def test_email_smtp_starttls_delivery(monkeypatch):
    mock_smtp_instance = MagicMock()
    mock_smtp_cls = MagicMock(return_value=mock_smtp_instance)
    monkeypatch.setattr("app.services.email_service.smtplib.SMTP", mock_smtp_cls)
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "smtp")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_SERVER", "smtp.gmail.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PORT", 587)
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USER", "bot@codenixia.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PASSWORD", "app-pass-123")
    monkeypatch.setattr("app.services.email_service.settings.ADMIN_EMAIL", "admissions@codenixia.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USE_TLS", True)

    result = send_test_email("admin@codenixia.com")
    assert result["ok"] is True
    assert result["status"] == "sent"
    mock_smtp_cls.assert_called_once_with("smtp.gmail.com", 587, timeout=15)
    mock_smtp_instance.starttls.assert_called_once()
    mock_smtp_instance.login.assert_called_once_with("bot@codenixia.com", "app-pass-123")
    mock_smtp_instance.sendmail.assert_called_once()


def test_email_smtp_ssl_port_465(monkeypatch):
    mock_ssl_instance = MagicMock()
    mock_ssl_cls = MagicMock(return_value=mock_ssl_instance)
    monkeypatch.setattr("app.services.email_service.smtplib.SMTP_SSL", mock_ssl_cls)
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "smtp")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_SERVER", "smtp.gmail.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PORT", 465)
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USER", "bot@codenixia.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PASSWORD", "app-pass-123")
    monkeypatch.setattr("app.services.email_service.settings.ADMIN_EMAIL", "admissions@codenixia.com")

    result = send_test_email("admin@codenixia.com")
    assert result["ok"] is True
    mock_ssl_cls.assert_called_once_with("smtp.gmail.com", 465, timeout=15)
    mock_ssl_instance.login.assert_called_once()


def test_admin_email_endpoints_and_resend(monkeypatch):
    monkeypatch.setattr("app.routes.admin.settings.ADMIN_PASSWORD", "secret123")
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "outbox")

    # Create lead first
    res = client.post(
        "/api/leads",
        json={
            "name": "Alex Morgan",
            "email": "alex@example.com",
            "interest": "Cloud Computing & Architecture",
            "message": "Tell me about IAM labs",
        },
    )
    assert res.status_code == 201
    lead_id = res.json()["lead_id"]

    # Check email status endpoint
    status_res = client.get("/api/admin/email-status", headers={"X-Admin-Password": "secret123"})
    assert status_res.status_code == 200
    assert status_res.json()["email"]["ready"] is True

    # Trigger test email endpoint
    test_res = client.post(
        "/api/admin/test-email",
        json={"recipient": "qa@example.com"},
        headers={"X-Admin-Password": "secret123"},
    )
    assert test_res.status_code == 200
    assert test_res.json()["result"]["ok"] is True

    # Resend for specific lead
    resend_res = client.post(
        f"/api/admin/leads/{lead_id}/resend-email",
        headers={"X-Admin-Password": "secret123"},
    )
    assert resend_res.status_code == 200
    assert resend_res.json()["result"]["ok"] is True

    # Check email logs endpoint
    logs_res = client.get("/api/admin/emails", headers={"X-Admin-Password": "secret123"})
    assert logs_res.status_code == 200
    assert logs_res.json()["count"] >= 2


def test_chat_survives_db_logging_failure(monkeypatch):
    monkeypatch.setattr("app.services.llm_service.settings.GEMINI_API_KEY", "")
    monkeypatch.setattr(
        "app.routes.chat.get_db_connection",
        lambda: (_ for _ in ()).throw(RuntimeError("Simulated DB failure")),
    )
    res = client.post("/api/chat", json={"session_id": "s-err", "message": "Hello"})
    assert res.status_code == 200
    assert "created_at" in res.json()


def test_whitespace_validation_rejected():
    with pytest.raises(ValidationError):
        LeadCreateRequest(name="   ", email="a@b.com", interest="AI")

    with pytest.raises(ValidationError):
        ChatRequest(session_id="sess", message="   ")


def test_frontend_contains_business_info_details():
    res = client.get("/")
    assert res.status_code == 200
    html = res.text
    for expected in [
        "AI &amp; Business Automation Bootcamp",
        "$499",
        "Data Science &amp; Advanced Data Analytics",
        "$799",
        "Cloud Computing &amp; Architecture",
        "DevOps &amp; CI/CD Engineering",
        "$699",
        "100% money-back guarantee within the first 7 days",
        "24 hours",
        "Certificate of Completion",
        "mock technical interviews",
        "marvel16com@gmail.com",
        "Codenixia AI Agent",
        "Ask Codenixia AI",
    ]:
        assert expected in html, f"Missing expected business info in UI: {expected}"


def test_calm_saas_palette_applied():
    res = client.get("/static/css/style.css")
    assert res.status_code == 200
    css = res.text
    for color in ["#101828", "#2F6BFF", "#475467", "#D0D5DD", "#FFFFFF"]:
        assert color in css, f"Missing Calm SaaS color {color}"


def test_email_status_never_leaks_password(monkeypatch):
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PASSWORD", "super_secret_pw")
    status = get_email_service_status()
    assert "super_secret_pw" not in str(status)
    assert status["smtp_password_set"] is True


def test_email_auto_mode_falls_back_to_outbox_when_unconfigured(monkeypatch, tmp_path):
    outbox_dir = tmp_path / "auto_outbox"
    monkeypatch.setattr("app.services.email_service.OUTBOX_DIR", outbox_dir)
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "auto")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USER", "your_email@gmail.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PASSWORD", "your_email_password")

    status = get_email_service_status()
    assert status["ready"] is True
    assert status["effective_provider"] == "outbox"

    result = send_test_email("student@example.com")
    assert result["ok"] is True
    assert result["status"] == "sent_outbox"
    assert len(list(outbox_dir.glob("*.eml"))) == 1


def test_email_https_providers_brevo_resend_webhook(monkeypatch):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_resp
    monkeypatch.setattr("app.services.email_service.httpx.Client", MagicMock(return_value=mock_client))

    # Brevo
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "brevo")
    monkeypatch.setattr("app.services.email_service.settings.BREVO_API_KEY", "xkeysib-test")
    assert send_test_email("a@example.com")["status"] == "sent"

    # Resend
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "resend")
    monkeypatch.setattr("app.services.email_service.settings.RESEND_API_KEY", "re_test")
    assert send_test_email("b@example.com")["status"] == "sent"

    # Webhook
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "webhook")
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_WEBHOOK_URL", "https://script.google.com/macros/s/demo/exec")
    assert send_test_email("c@example.com")["status"] == "sent"


def test_email_auto_mode_handles_blocked_smtp_port_gracefully(monkeypatch, tmp_path):
    outbox_dir = tmp_path / "blocked_smtp_outbox"
    monkeypatch.setattr("app.services.email_service.OUTBOX_DIR", outbox_dir)
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "auto")
    monkeypatch.setattr("app.services.email_service.settings.BREVO_API_KEY", "")
    monkeypatch.setattr("app.services.email_service.settings.RESEND_API_KEY", "")
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_WEBHOOK_URL", "")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USER", "bot@codenixia.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PASSWORD", "app-pass-123")
    monkeypatch.setattr(
        "app.services.email_service._open_smtp_client",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError(101, "Network is unreachable")),
    )

    result = send_test_email("student@example.com")
    assert result["ok"] is True
    assert result["status"] == "sent_outbox"
    assert "Render Free Tier blocks outbound SMTP" in (result["error"] or "")


def test_render_environment_auto_skips_blocked_smtp_and_flags_smtp_mode(monkeypatch, tmp_path):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("RENDER_ALLOW_SMTP", raising=False)
    monkeypatch.setattr("app.services.email_service.OUTBOX_DIR", tmp_path / "render_outbox")
    monkeypatch.setattr("app.services.email_service.settings.BREVO_API_KEY", "")
    monkeypatch.setattr("app.services.email_service.settings.RESEND_API_KEY", "")
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_WEBHOOK_URL", "")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USER", "bot@codenixia.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PASSWORD", "app-pass-123")

    # Explicit smtp mode on Render Free Tier warns immediately
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "smtp")
    smtp_status = get_email_service_status()
    assert smtp_status["ready"] is False
    assert "Render Free Tier blocks outbound SMTP" in smtp_status["reason"]

    # Auto mode on Render skips blocked SMTP immediately without hanging
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "auto")
    auto_status = get_email_service_status()
    assert auto_status["ready"] is True
    assert auto_status["effective_provider"] == "outbox"
    res = send_test_email("student@example.com")
    assert res["ok"] is True
    assert res["status"] == "sent_outbox"


def test_webhook_rejects_placeholder_dev_and_404_html(monkeypatch):
    monkeypatch.setattr("app.services.email_service.settings.EMAIL_MODE", "webhook")

    # Literal '...' placeholder
    monkeypatch.setattr(
        "app.services.email_service.settings.EMAIL_WEBHOOK_URL",
        "https://script.google.com/macros/s/.../exec",
    )
    r1 = send_test_email("a@example.com")
    assert r1["status"] == "skipped_no_config"
    assert "placeholder" in r1["error"]

    # '/dev' test deployment URL
    monkeypatch.setattr(
        "app.services.email_service.settings.EMAIL_WEBHOOK_URL",
        "https://script.google.com/macros/s/AKfycb123/dev",
    )
    r2 = send_test_email("a@example.com")
    assert r2["status"] == "failed"
    assert "/exec" in r2["error"]

    # 404 HTML response returns clean guidance instead of raw HTML
    mock_resp = MagicMock()
    mock_resp.status_code = 404
    mock_resp.text = "<!DOCTYPE html><html><body>ppConfig</body></html>"
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_resp
    monkeypatch.setattr("app.services.email_service.httpx.Client", MagicMock(return_value=mock_client))
    monkeypatch.setattr(
        "app.services.email_service.settings.EMAIL_WEBHOOK_URL",
        "https://script.google.com/macros/s/AKfycb123/exec",
    )
    r3 = send_test_email("a@example.com")
    assert r3["status"] == "failed"
    assert "<!DOCTYPE" not in r3["error"]
    assert "Who has access: Anyone" in r3["error"]


def test_phone_validation_strictly_10_digits():
    # Valid 10 digits and None/empty
    assert LeadCreateRequest(name="Sam", email="sam@example.com", phone="9876543210", interest="AI").phone == "9876543210"
    assert LeadCreateRequest(name="Sam", email="sam@example.com", phone="", interest="AI").phone is None

    # Less than 10, more than 10 (e.g. 12), or non-digits rejected
    for bad_phone in ["123456789", "12345678901", "123456789012", "987-654-3210", "98765abcde"]:
        with pytest.raises(ValidationError):
            LeadCreateRequest(name="Sam", email="sam@example.com", phone=bad_phone, interest="AI")

    # API endpoint rejects 12-digit phone with 422
    res = client.post(
        "/api/leads",
        json={
            "name": "Sam",
            "email": "sam@example.com",
            "phone": "123456789012",
            "interest": "Cloud Computing & Architecture",
        },
    )
    assert res.status_code == 422


def test_admin_ui_hides_internal_env_and_server_details():
    js_res = client.get("/static/js/admin.js")
    assert js_res.status_code == 200
    js = js_res.text
    assert "Invalid password. Please try again." in js
    assert "Check ADMIN_PASSWORD in .env" not in js
    assert "<strong>Sender:</strong>" not in js
    assert "<strong>Server:</strong>" not in js


def test_student_confirmation_email_minimizes_spam_triggers():
    from app.services.email_service import _render_student_confirmation_email

    subject, text_body, html_body = _render_student_confirmation_email(
        12, "Aniket Pardhi", "Cloud Computing & Architecture"
    )
    combined = f"{subject}\n{text_body}\n{html_body}".lower()
    for trigger in ["100%", "money-back", "guarantee", "text-transform: uppercase", "style=", "reference #"]:
        assert trigger not in combined
    assert "aniket" in combined
    assert "cloud computing & architecture" in combined

    js_res = client.get("/static/js/admin.js")
    assert "MailApp.sendEmail(mail);" in js_res.text


def test_lead_submission_popup_message_present():
    index_res = client.get("/")
    assert index_res.status_code == 200
    assert "lead-popup-modal" in index_res.text
    assert "Email forwarded successfully. Please check your spam folder." in index_res.text

    lead_js_res = client.get("/static/js/lead.js")
    assert lead_js_res.status_code == 200
    assert "Email forwarded successfully. Please check your spam folder." in lead_js_res.text


def test_postgres_url_normalization_and_wrapper(monkeypatch):
    from app.database import (
        _PgConnectionWrapper,
        _convert_qmark_to_pyformat,
        get_database_url,
        init_db,
        is_postgres_enabled,
    )

    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@ep-demo.neon.tech/neondb?sslmode=require")
    assert get_database_url().startswith("postgresql://")
    assert is_postgres_enabled() is True

    # Placeholder conversion preserves '?' inside literals
    sql = _convert_qmark_to_pyformat("SELECT * FROM leads WHERE name = '?' AND id = ?")
    assert sql == "SELECT * FROM leads WHERE name = '?' AND id = %s"

    # Mock psycopg wrapper handles INSERT ... RETURNING id and init_db
    mock_pg_cursor = MagicMock()
    mock_pg_cursor.fetchone.return_value = {"id": 42}
    mock_pg_conn = MagicMock()
    mock_pg_conn.cursor.return_value = mock_pg_cursor

    wrapped_conn = _PgConnectionWrapper(mock_pg_conn)
    monkeypatch.setattr("app.database._connect_postgres", lambda url: wrapped_conn)

    init_db()
    executed_sqls = [call.args[0] for call in mock_pg_cursor.execute.call_args_list]
    assert any("SERIAL PRIMARY KEY" in s for s in executed_sqls)

    cur = wrapped_conn.cursor()
    cur.execute(
        "INSERT INTO leads (name, email, interest, created_at) VALUES (?, ?, ?, ?)",
        ("Ana", "ana@example.com", "AI", "2026-12-04 00:00:00"),
    )
    assert cur.lastrowid == 42
    last_query = mock_pg_cursor.execute.call_args_list[-1].args[0]
    assert "RETURNING id" in last_query
    assert "%s" in last_query
