import hmac
from typing import Optional
from dotenv import set_key
from fastapi import APIRouter, Header, HTTPException
from app.config import ENV_FILE, settings
from app.database import get_db_connection
from app.models import EmailConfigUpdateRequest, TestEmailRequest
from app.services.email_service import (
    get_email_service_status,
    resend_lead_email,
    send_test_email,
)

router = APIRouter(prefix="/api/admin", tags=["Admin"])


def verify_admin_password(x_admin_password: str = Header(...)):
    """Dependency helper to verify admin password from request headers."""
    expected = settings.ADMIN_PASSWORD or ""
    if not hmac.compare_digest(x_admin_password, expected):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Invalid admin password.",
        )
    return True


@router.post("/verify")
def verify_login(x_admin_password: str = Header(...)):
    """Verifies the password entered on the admin login page."""
    verify_admin_password(x_admin_password)
    return {"status": "success", "message": "Password verified successfully."}


@router.get("/leads")
def get_admin_leads(x_admin_password: str = Header(...)):
    """
    Protected endpoint: Retrieves all captured leads from SQLite.
    Requires X-Admin-Password header.
    """
    verify_admin_password(x_admin_password)

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM leads ORDER BY id DESC")
        rows = cursor.fetchall()
        leads_list = [dict(row) for row in rows]
        return {"status": "success", "count": len(leads_list), "leads": leads_list}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if conn is not None:
            conn.close()


@router.get("/chats")
def get_admin_chats(x_admin_password: str = Header(...)):
    """
    Protected endpoint: Retrieves all chat interaction logs from SQLite.
    Requires X-Admin-Password header.
    """
    verify_admin_password(x_admin_password)

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM chat_logs ORDER BY id DESC")
        rows = cursor.fetchall()
        chats_list = [dict(row) for row in rows]
        return {"status": "success", "count": len(chats_list), "chats": chats_list}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if conn is not None:
            conn.close()


@router.get("/email-status")
def get_email_status(x_admin_password: str = Header(...)):
    """Returns current SMTP / Outbox readiness and configuration summary."""
    verify_admin_password(x_admin_password)
    return {"status": "success", "email": get_email_service_status()}


@router.get("/emails")
def get_email_logs(x_admin_password: str = Header(...)):
    """Retrieves recent email delivery logs and local outbox entries."""
    verify_admin_password(x_admin_password)

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM email_logs ORDER BY id DESC LIMIT 100")
        rows = cursor.fetchall()
        logs = [dict(row) for row in rows]
        return {"status": "success", "count": len(logs), "emails": logs}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")
    finally:
        if conn is not None:
            conn.close()


@router.post("/test-email")
def trigger_test_email(
    payload: Optional[TestEmailRequest] = None,
    x_admin_password: str = Header(...),
):
    """Sends a diagnostic test email using the active email configuration."""
    verify_admin_password(x_admin_password)
    recipient = payload.recipient if payload else None
    result = send_test_email(recipient=recipient)
    return {
        "status": "success" if result["ok"] else "warning",
        "result": result,
    }


@router.post("/email-config")
def update_email_config(
    payload: EmailConfigUpdateRequest,
    x_admin_password: str = Header(...),
):
    """Updates email delivery settings at runtime (and optionally persists to .env)."""
    verify_admin_password(x_admin_password)

    updates = {}
    if payload.email_mode is not None:
        settings.EMAIL_MODE = payload.email_mode
        updates["EMAIL_MODE"] = payload.email_mode
    if payload.smtp_server is not None:
        settings.SMTP_SERVER = payload.smtp_server.strip()
        updates["SMTP_SERVER"] = settings.SMTP_SERVER
    if payload.smtp_port is not None:
        settings.SMTP_PORT = payload.smtp_port
        updates["SMTP_PORT"] = str(payload.smtp_port)
    if payload.smtp_user is not None:
        settings.SMTP_USER = payload.smtp_user.strip()
        updates["SMTP_USER"] = settings.SMTP_USER
    if payload.smtp_password is not None and payload.smtp_password.strip() != "":
        settings.SMTP_PASSWORD = payload.smtp_password
        updates["SMTP_PASSWORD"] = payload.smtp_password
    if payload.smtp_from_email is not None:
        settings.SMTP_FROM_EMAIL = payload.smtp_from_email.strip()
        updates["SMTP_FROM_EMAIL"] = settings.SMTP_FROM_EMAIL
    if payload.smtp_from_name is not None:
        settings.SMTP_FROM_NAME = payload.smtp_from_name.strip()
        updates["SMTP_FROM_NAME"] = settings.SMTP_FROM_NAME
    if payload.smtp_use_tls is not None:
        settings.SMTP_USE_TLS = payload.smtp_use_tls
        updates["SMTP_USE_TLS"] = "true" if payload.smtp_use_tls else "false"
    if payload.admin_email is not None:
        settings.ADMIN_EMAIL = str(payload.admin_email)
        updates["ADMIN_EMAIL"] = settings.ADMIN_EMAIL
    if payload.send_confirmation_email is not None:
        settings.SEND_CONFIRMATION_EMAIL = payload.send_confirmation_email
        updates["SEND_CONFIRMATION_EMAIL"] = (
            "true" if payload.send_confirmation_email else "false"
        )
    if payload.brevo_api_key is not None and payload.brevo_api_key.strip() != "":
        settings.BREVO_API_KEY = payload.brevo_api_key.strip()
        updates["BREVO_API_KEY"] = settings.BREVO_API_KEY
    if payload.resend_api_key is not None and payload.resend_api_key.strip() != "":
        settings.RESEND_API_KEY = payload.resend_api_key.strip()
        updates["RESEND_API_KEY"] = settings.RESEND_API_KEY
    if payload.email_webhook_url is not None:
        settings.EMAIL_WEBHOOK_URL = payload.email_webhook_url.strip()
        updates["EMAIL_WEBHOOK_URL"] = settings.EMAIL_WEBHOOK_URL
    if payload.email_webhook_secret is not None and payload.email_webhook_secret.strip() != "":
        settings.EMAIL_WEBHOOK_SECRET = payload.email_webhook_secret.strip()
        updates["EMAIL_WEBHOOK_SECRET"] = settings.EMAIL_WEBHOOK_SECRET

    if payload.persist_to_env and updates:
        if not ENV_FILE.exists():
            ENV_FILE.touch()
        for key, value in updates.items():
            set_key(str(ENV_FILE), key, value)

    return {"status": "success", "email": get_email_service_status()}


@router.post("/leads/{lead_id}/resend-email")
def resend_email_for_lead(lead_id: int, x_admin_password: str = Header(...)):
    """Retries sending notification & confirmation emails for a specific lead."""
    verify_admin_password(x_admin_password)
    try:
        result = resend_lead_email(lead_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    return {
        "status": "success" if result["ok"] else "warning",
        "lead_id": lead_id,
        "result": result,
    }


@router.post("/leads/resend-pending")
def resend_pending_emails(x_admin_password: str = Header(...)):
    """Retries email delivery for all leads not currently marked as 'sent'."""
    verify_admin_password(x_admin_password)

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM leads WHERE email_status NOT IN ('sent', 'sent_outbox') ORDER BY id DESC"
        )
        lead_ids = [row["id"] for row in cursor.fetchall()]
    finally:
        if conn is not None:
            conn.close()

    processed = []
    for lid in lead_ids:
        res = resend_lead_email(lid)
        processed.append({"lead_id": lid, **res})

    return {
        "status": "success",
        "processed_count": len(processed),
        "results": processed,
    }
