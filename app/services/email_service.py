import html
import os
import smtplib
import socket
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx

from app.config import settings
from app.database import get_db_connection

BASE_DIR = Path(__file__).resolve().parent.parent.parent
OUTBOX_DIR = BASE_DIR / "app" / "data" / "outbox"

PLACEHOLDER_USERS = {"", "your_email@gmail.com", "your_email@example.com"}
PLACEHOLDER_PASSWORDS = {"", "your_email_password", "your_app_password_here"}


def _ipv4_create_connection(host: str, port: int, timeout: float, source_address=None):
    """Connects using IPv4 (AF_INET) first to avoid cloud container IPv6 Errno 101 issues."""
    last_err: Optional[OSError] = None
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    except OSError:
        infos = []

    for family, socktype, proto, _, sockaddr in infos:
        sock = None
        try:
            sock = socket.socket(family, socktype, proto)
            sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(sockaddr)
            return sock
        except OSError as exc:
            last_err = exc
            if sock is not None:
                sock.close()

    if last_err is not None:
        raise last_err
    return socket.create_connection((host, port), timeout, source_address)


def is_render_environment() -> bool:
    return os.getenv("RENDER", "").strip().lower() in ("1", "true", "yes")


def render_allows_smtp() -> bool:
    return os.getenv("RENDER_ALLOW_SMTP", "").strip().lower() in ("1", "true", "yes")


def _open_smtp_client(host: str, port: int, use_ssl: bool):
    """Opens smtplib client, preferring IPv4 sockets when using real stdlib classes."""
    timeout = getattr(settings, "SMTP_TIMEOUT", 15)
    cls = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    if isinstance(cls, type):
        class _IPv4Client(cls):  # type: ignore[misc, valid-type]
            def _get_socket(self, target_host, target_port, sock_timeout):
                return _ipv4_create_connection(
                    target_host, target_port, sock_timeout, self.source_address
                )

        return _IPv4Client(host, port, timeout=timeout)
    return cls(host, port, timeout=timeout)


def is_local_smtp_server() -> bool:
    return settings.SMTP_SERVER.lower() in {"localhost", "127.0.0.1", "::1"}


def is_smtp_configured() -> Tuple[bool, Optional[str]]:
    """Checks whether SMTP credentials are valid and non-placeholder."""
    if not settings.SMTP_SERVER:
        return False, "SMTP_SERVER is not set."

    if is_local_smtp_server():
        return True, None

    smtp_user = (settings.SMTP_USER or "").strip()
    smtp_password = settings.SMTP_PASSWORD or ""

    if smtp_user in PLACEHOLDER_USERS:
        return (
            False,
            "SMTP_USER is not configured. Set SMTP_USER & SMTP_PASSWORD, or use an HTTPS email provider (Brevo/Resend/Webhook) on Render Free Tier.",
        )

    if smtp_password in PLACEHOLDER_PASSWORDS:
        return (
            False,
            "SMTP_PASSWORD is not configured. Add an App Password, or use an HTTPS email provider (Brevo/Resend/Webhook) on Render Free Tier.",
        )

    if not settings.ADMIN_EMAIL:
        return False, "ADMIN_EMAIL is not configured."

    return True, None


def is_brevo_configured() -> bool:
    return bool((settings.BREVO_API_KEY or "").strip())


def is_resend_configured() -> bool:
    return bool((settings.RESEND_API_KEY or "").strip())


def is_webhook_configured() -> bool:
    url = (settings.EMAIL_WEBHOOK_URL or "").strip().strip('"').strip("'")
    if not (url.startswith("https://") or url.startswith("http://")):
        return False
    if "..." in url:
        return False
    return True


def _get_sender_email() -> str:
    if settings.SMTP_FROM_EMAIL:
        return settings.SMTP_FROM_EMAIL
    if settings.SMTP_USER and settings.SMTP_USER not in PLACEHOLDER_USERS:
        return settings.SMTP_USER
    return settings.ADMIN_EMAIL or "marvel16com@gmail.com"


def _log_email_event(
    lead_id: Optional[int],
    email_type: str,
    recipient: str,
    subject: str,
    body_preview: str,
    status: str,
    error_message: Optional[str],
    provider: str,
    eml_path: Optional[str] = None,
) -> None:
    """Persists every email delivery attempt into email_logs."""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO email_logs (
                lead_id, email_type, recipient, subject, body_preview,
                status, error_message, provider, eml_path, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lead_id,
                email_type,
                recipient,
                subject,
                body_preview[:500] if body_preview else "",
                status,
                error_message,
                provider,
                eml_path,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
    except Exception as exc:
        print(f"Database error logging email event: {exc}")
    finally:
        if conn is not None:
            conn.close()


def _update_lead_email_status(
    lead_id: int,
    status: str,
    error_message: Optional[str] = None,
    confirmation_status: Optional[str] = None,
) -> None:
    """Updates email_status (and optional error / confirmation status) on a lead."""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        if confirmation_status is not None:
            cursor.execute(
                """
                UPDATE leads
                SET email_status = ?, email_error = ?, confirmation_status = ?
                WHERE id = ?
                """,
                (status, error_message, confirmation_status, lead_id),
            )
        else:
            cursor.execute(
                """
                UPDATE leads
                SET email_status = ?, email_error = ?
                WHERE id = ?
                """,
                (status, error_message, lead_id),
            )
        conn.commit()
    except Exception as exc:
        print(f"Database error updating email status: {exc}")
    finally:
        if conn is not None:
            conn.close()


def _build_mime_message(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
    reply_to: Optional[str] = None,
) -> MIMEMultipart:
    sender_email = _get_sender_email()
    sender_name = settings.SMTP_FROM_NAME or "Codenixia Admissions"

    msg = MIMEMultipart("alternative")
    msg["From"] = formataddr((sender_name, sender_email))
    msg["To"] = to_email
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to

    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    return msg


def _write_outbox_eml(msg: MIMEMultipart, email_type: str, lead_id: Optional[int]) -> str:
    os.makedirs(OUTBOX_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    prefix = f"lead_{lead_id}" if lead_id is not None else "system"
    file_path = OUTBOX_DIR / f"{ts}_{prefix}_{email_type}.eml"
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(msg.as_string())
    return str(file_path)


def _send_via_outbox(
    msg: MIMEMultipart,
    to_email: str,
    subject: str,
    text_body: str,
    lead_id: Optional[int],
    email_type: str,
    note: Optional[str] = None,
) -> Tuple[bool, str, Optional[str]]:
    try:
        eml_path = _write_outbox_eml(msg, email_type, lead_id)
        _log_email_event(
            lead_id=lead_id,
            email_type=email_type,
            recipient=to_email,
            subject=subject,
            body_preview=text_body,
            status="sent_outbox",
            error_message=note,
            provider="local_outbox",
            eml_path=eml_path,
        )
        return True, "sent_outbox", note
    except Exception as exc:
        err = f"Failed to write outbox email: {exc}"
        _log_email_event(
            lead_id=lead_id,
            email_type=email_type,
            recipient=to_email,
            subject=subject,
            body_preview=text_body,
            status="failed",
            error_message=err,
            provider="local_outbox",
        )
        return False, "failed", err


def _send_via_brevo(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
    reply_to: Optional[str],
    lead_id: Optional[int],
    email_type: str,
) -> Tuple[bool, str, Optional[str]]:
    if not is_brevo_configured():
        reason = "BREVO_API_KEY is not configured."
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "skipped_no_config", reason, "brevo")
        return False, "skipped_no_config", reason

    sender_email = _get_sender_email()
    sender_name = settings.SMTP_FROM_NAME or "Codenixia Admissions"
    payload: Dict[str, Any] = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": text_body,
        "htmlContent": html_body,
    }
    if reply_to:
        payload["replyTo"] = {"email": reply_to}

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": settings.BREVO_API_KEY,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json=payload,
            )
        if 200 <= resp.status_code < 300:
            _log_email_event(lead_id, email_type, to_email, subject, text_body, "sent", None, "brevo")
            return True, "sent", None
        err = f"Brevo HTTP {resp.status_code}: {resp.text[:300]}"
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "failed", err, "brevo")
        return False, "failed", err
    except Exception as exc:
        err = f"Brevo error: {type(exc).__name__}: {exc}"
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "failed", err, "brevo")
        return False, "failed", err


def _send_via_resend(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
    reply_to: Optional[str],
    lead_id: Optional[int],
    email_type: str,
) -> Tuple[bool, str, Optional[str]]:
    if not is_resend_configured():
        reason = "RESEND_API_KEY is not configured."
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "skipped_no_config", reason, "resend")
        return False, "skipped_no_config", reason

    sender_email = settings.SMTP_FROM_EMAIL or "onboarding@resend.dev"
    sender_name = settings.SMTP_FROM_NAME or "Codenixia Admissions"
    payload: Dict[str, Any] = {
        "from": formataddr((sender_name, sender_email)),
        "to": [to_email],
        "subject": subject,
        "text": text_body,
        "html": html_body,
    }
    if reply_to:
        payload["reply_to"] = reply_to

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        if 200 <= resp.status_code < 300:
            _log_email_event(lead_id, email_type, to_email, subject, text_body, "sent", None, "resend")
            return True, "sent", None
        err = f"Resend HTTP {resp.status_code}: {resp.text[:300]}"
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "failed", err, "resend")
        return False, "failed", err
    except Exception as exc:
        err = f"Resend error: {type(exc).__name__}: {exc}"
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "failed", err, "resend")
        return False, "failed", err


def _send_via_webhook(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
    reply_to: Optional[str],
    lead_id: Optional[int],
    email_type: str,
) -> Tuple[bool, str, Optional[str]]:
    url = (settings.EMAIL_WEBHOOK_URL or "").strip().strip('"').strip("'")
    if "..." in url:
        reason = (
            "EMAIL_WEBHOOK_URL still contains the '...' placeholder. "
            "Replace it with your real Google Apps Script Web App '/exec' URL."
        )
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "skipped_no_config", reason, "webhook")
        return False, "skipped_no_config", reason

    if not is_webhook_configured():
        reason = "EMAIL_WEBHOOK_URL is not configured."
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "skipped_no_config", reason, "webhook")
        return False, "skipped_no_config", reason

    if "script.google.com" in url and (url.endswith("/dev") or url.endswith("/edit")):
        reason = (
            "Invalid Google Apps Script URL ('/dev' or '/edit' cannot receive external POSTs). "
            "Use the deployed Web App URL ending in '/exec' with 'Who has access: Anyone'."
        )
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "failed", reason, "webhook")
        return False, "failed", reason

    payload: Dict[str, Any] = {
        "to": to_email,
        "subject": subject,
        "text": text_body,
        "html": html_body,
        "reply_to": reply_to or _get_sender_email(),
        "from_name": settings.SMTP_FROM_NAME or "Codenixia Admissions",
        "from_email": _get_sender_email(),
        "email_type": email_type,
        "lead_id": lead_id,
    }
    if settings.EMAIL_WEBHOOK_SECRET:
        payload["secret"] = settings.EMAIL_WEBHOOK_SECRET

    try:
        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            resp = client.post(
                url,
                headers={"Content-Type": "application/json"},
                json=payload,
            )
        raw_text = resp.text if isinstance(resp.text, str) else ""
        body_lower = raw_text.lstrip().lower()
        is_html_error = body_lower.startswith("<!doctype html") or body_lower.startswith("<html")

        if 200 <= resp.status_code < 300 and not is_html_error:
            _log_email_event(lead_id, email_type, to_email, subject, text_body, "sent", None, "webhook")
            return True, "sent", None

        if resp.status_code == 404 or is_html_error:
            err = (
                f"Webhook HTTP {resp.status_code}: Invalid or unauthorized Apps Script URL. "
                "Verify Deploy -> Web app -> 'Execute as: Me', 'Who has access: Anyone', "
                "and use the exact '/macros/s/<DEPLOYMENT_ID>/exec' URL (remove any '/u/0/' or '/dev')."
            )
        else:
            err = f"Webhook HTTP {resp.status_code}: {raw_text[:250]}"
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "failed", err, "webhook")
        return False, "failed", err
    except Exception as exc:
        err = f"Webhook error: {type(exc).__name__}: {exc}"
        _log_email_event(lead_id, email_type, to_email, subject, text_body, "failed", err, "webhook")
        return False, "failed", err


def _send_via_smtp(
    msg: MIMEMultipart,
    to_email: str,
    subject: str,
    text_body: str,
    lead_id: Optional[int],
    email_type: str,
) -> Tuple[bool, str, Optional[str]]:
    configured, reason = is_smtp_configured()
    if not configured:
        _log_email_event(
            lead_id=lead_id,
            email_type=email_type,
            recipient=to_email,
            subject=subject,
            body_preview=text_body,
            status="skipped_no_config",
            error_message=reason,
            provider="smtp",
        )
        return False, "skipped_no_config", reason

    sender_email = _get_sender_email()
    server = None
    try:
        server = _open_smtp_client(
            settings.SMTP_SERVER,
            settings.SMTP_PORT,
            use_ssl=(settings.SMTP_PORT == 465),
        )
        if settings.SMTP_PORT != 465:
            server.ehlo()
            if settings.SMTP_USE_TLS and not is_local_smtp_server():
                server.starttls()
                server.ehlo()

        if (
            settings.SMTP_USER not in PLACEHOLDER_USERS
            and settings.SMTP_PASSWORD not in PLACEHOLDER_PASSWORDS
        ):
            try:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            except (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected) as auth_exc:
                hint = ""
                if "gmail" in (settings.SMTP_SERVER or "").lower():
                    hint = (
                        " Gmail requires 2-Step Verification + a 16-character App Password "
                        "(regular Google account passwords are rejected by smtp.gmail.com)."
                    )
                raise smtplib.SMTPAuthenticationError(
                    535, f"SMTP authentication failed ({auth_exc}).{hint}"
                ) from auth_exc

        server.sendmail(sender_email, [to_email], msg.as_string())
        _log_email_event(
            lead_id=lead_id,
            email_type=email_type,
            recipient=to_email,
            subject=subject,
            body_preview=text_body,
            status="sent",
            error_message=None,
            provider="smtp",
        )
        return True, "sent", None
    except OSError as exc:
        err = (
            f"{type(exc).__name__}: {exc}. Render Free Tier blocks outbound SMTP ports (25/465/587). "
            "Switch EMAIL_MODE to 'brevo', 'resend', or 'webhook' (Google Apps Script over HTTPS port 443), or use 'outbox'."
        )
        _log_email_event(
            lead_id=lead_id,
            email_type=email_type,
            recipient=to_email,
            subject=subject,
            body_preview=text_body,
            status="failed",
            error_message=err,
            provider="smtp",
        )
        return False, "failed", err
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
        _log_email_event(
            lead_id=lead_id,
            email_type=email_type,
            recipient=to_email,
            subject=subject,
            body_preview=text_body,
            status="failed",
            error_message=err,
            provider="smtp",
        )
        return False, "failed", err
    finally:
        if server is not None:
            try:
                server.quit()
            except Exception:
                pass


def send_email_message(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
    reply_to: Optional[str] = None,
    lead_id: Optional[int] = None,
    email_type: str = "notification",
) -> Tuple[bool, str, Optional[str]]:
    """
    Delivers an email via the active provider:
    - 'brevo' / 'resend' / 'webhook' (HTTPS port 443 — works on Render Free Tier)
    - 'smtp' (IPv4-first SMTP STARTTLS/SSL)
    - 'outbox' (local .eml storage)
    - 'auto' (prefers HTTPS provider -> SMTP -> Local Outbox fallback)
    """
    mode = (settings.EMAIL_MODE or "smtp").lower()
    msg = _build_mime_message(
        to_email=to_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        reply_to=reply_to,
    )

    if mode == "outbox":
        return _send_via_outbox(msg, to_email, subject, text_body, lead_id, email_type)
    if mode == "brevo":
        return _send_via_brevo(to_email, subject, text_body, html_body, reply_to, lead_id, email_type)
    if mode == "resend":
        return _send_via_resend(to_email, subject, text_body, html_body, reply_to, lead_id, email_type)
    if mode == "webhook":
        return _send_via_webhook(to_email, subject, text_body, html_body, reply_to, lead_id, email_type)

    if mode == "auto":
        if is_brevo_configured():
            return _send_via_brevo(to_email, subject, text_body, html_body, reply_to, lead_id, email_type)
        if is_resend_configured():
            return _send_via_resend(to_email, subject, text_body, html_body, reply_to, lead_id, email_type)
        if is_webhook_configured():
            return _send_via_webhook(to_email, subject, text_body, html_body, reply_to, lead_id, email_type)
        smtp_ok, _ = is_smtp_configured()
        if smtp_ok and not (is_render_environment() and not render_allows_smtp()):
            ok, status, err = _send_via_smtp(msg, to_email, subject, text_body, lead_id, email_type)
            if ok:
                return ok, status, err
            return _send_via_outbox(
                msg, to_email, subject, text_body, lead_id, email_type,
                note=f"Fallback to outbox after SMTP error: {err}",
            )
        outbox_note = (
            "Render Free Tier blocks SMTP ports 25/465/587; saved to Local Outbox. "
            "Set EMAIL_WEBHOOK_URL, BREVO_API_KEY, or RESEND_API_KEY for live inbox delivery."
            if (is_render_environment() and not render_allows_smtp())
            else None
        )
        return _send_via_outbox(
            msg, to_email, subject, text_body, lead_id, email_type, note=outbox_note
        )

    return _send_via_smtp(msg, to_email, subject, text_body, lead_id, email_type)


def _render_admin_email(
    lead_id: int, name: str, email: str, phone: Optional[str], interest: str, message: Optional[str]
) -> Tuple[str, str, str]:
    subject = f"New Codenixia Lead #{lead_id}: {name} - {interest}"
    phone_str = phone if phone else "Not provided"
    message_str = message if message else "None"

    text_body = (
        f"New inquiry received on Codenixia.\n\n"
        f"Lead ID: #{lead_id}\n"
        f"Name: {name}\n"
        f"Email: {email}\n"
        f"Phone: {phone_str}\n"
        f"Course Interest: {interest}\n"
        f"Message: {message_str}\n\n"
        f"Please follow up within 24 hours per Codenixia admissions SLA."
    )

    html_body = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #101828; max-width: 560px; margin: 0 auto; padding: 24px; border: 1px solid #D0D5DD; border-radius: 10px;">
      <p style="font-size: 12px; letter-spacing: 0.08em; text-transform: uppercase; color: #2F6BFF; margin: 0 0 8px;">Codenixia Admissions</p>
      <h2 style="font-size: 20px; margin: 0 0 16px; color: #101828;">New Lead Inquiry #{lead_id}</h2>
      <table style="width: 100%; border-collapse: collapse; font-size: 14px;">
        <tr><td style="padding: 8px 0; color: #475467; width: 130px; border-bottom: 1px solid #F2F4F7;">Full Name</td><td style="padding: 8px 0; font-weight: 600; border-bottom: 1px solid #F2F4F7;">{html.escape(name)}</td></tr>
        <tr><td style="padding: 8px 0; color: #475467; border-bottom: 1px solid #F2F4F7;">Email</td><td style="padding: 8px 0; border-bottom: 1px solid #F2F4F7;"><a href="mailto:{html.escape(email)}" style="color: #2F6BFF; text-decoration: none;">{html.escape(email)}</a></td></tr>
        <tr><td style="padding: 8px 0; color: #475467; border-bottom: 1px solid #F2F4F7;">Phone</td><td style="padding: 8px 0; border-bottom: 1px solid #F2F4F7;">{html.escape(phone_str)}</td></tr>
        <tr><td style="padding: 8px 0; color: #475467; border-bottom: 1px solid #F2F4F7;">Program</td><td style="padding: 8px 0; font-weight: 600; border-bottom: 1px solid #F2F4F7;">{html.escape(interest)}</td></tr>
        <tr><td style="padding: 8px 0; color: #475467; vertical-align: top;">Message</td><td style="padding: 8px 0;">{html.escape(message_str)}</td></tr>
      </table>
      <p style="margin: 20px 0 0; font-size: 13px; color: #475467;">Reply directly to this email to respond to {html.escape(name)} within the 24-hour SLA.</p>
    </div>
    """
    return subject, text_body, html_body


def _render_student_confirmation_email(
    lead_id: int, name: str, interest: str
) -> Tuple[str, str, str]:
    subject = f"We received your Codenixia inquiry ({interest})"
    text_body = (
        f"Hi {name},\n\n"
        f"Thank you for contacting Codenixia regarding {interest} (Reference #{lead_id}).\n\n"
        f"What happens next:\n"
        f"- An admissions counselor will review your inquiry and respond within 24 hours.\n"
        f"- Every program includes a verified Certificate of Completion with a unique credential ID, "
        f"resume reviews, mock technical interviews, and partner referral support.\n"
        f"- All enrollments are covered by our 7-day 100% money-back guarantee.\n\n"
        f"Best regards,\n"
        f"Codenixia Admissions Team\n"
        f"marvel16com@gmail.com"
    )
    html_body = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #101828; max-width: 560px; margin: 0 auto; padding: 24px; border: 1px solid #D0D5DD; border-radius: 10px;">
      <p style="font-size: 12px; letter-spacing: 0.08em; text-transform: uppercase; color: #2F6BFF; margin: 0 0 8px;">Codenixia</p>
      <h2 style="font-size: 20px; margin: 0 0 12px;">Thank you for your inquiry, {html.escape(name)}</h2>
      <p style="font-size: 14px; line-height: 1.6; color: #475467; margin: 0 0 16px;">
        We have logged your interest in <strong>{html.escape(interest)}</strong> (Reference #{lead_id}). Our admissions team will follow up with you within <strong>24 hours</strong>.
      </p>
      <div style="background: #F8FAFC; border: 1px solid #D0D5DD; border-radius: 8px; padding: 14px; font-size: 13px; color: #475467; line-height: 1.6;">
        <div style="font-weight: 600; color: #101828; margin-bottom: 6px;">Included with every Codenixia program:</div>
        <div>• Verified Certificate of Completion with secure credential ID</div>
        <div>• Resume reviews, mock technical interviews &amp; partner referrals</div>
        <div>• 100% money-back guarantee within the first 7 days</div>
      </div>
      <p style="margin: 20px 0 0; font-size: 12px; color: #475467;">Codenixia Admissions · marvel16com@gmail.com</p>
    </div>
    """
    return subject, text_body, html_body


def send_lead_notification_email(
    lead_id: int,
    name: str,
    email: str,
    phone: Optional[str],
    interest: str,
    message: Optional[str],
) -> Dict[str, Any]:
    """
    Sends an email notification to the admin when a new lead is captured,
    and optionally sends an automated confirmation email to the prospective student.
    Updates email_status, email_error, and confirmation_status in SQLite.
    """
    admin_subject, admin_text, admin_html = _render_admin_email(
        lead_id, name, email, phone, interest, message
    )
    ok, status, err = send_email_message(
        to_email=settings.ADMIN_EMAIL,
        subject=admin_subject,
        text_body=admin_text,
        html_body=admin_html,
        reply_to=email,
        lead_id=lead_id,
        email_type="admin_notification",
    )

    if not ok:
        print(f"Email notification status for Lead #{lead_id}: {status} ({err})")
        _update_lead_email_status(
            lead_id,
            status,
            error_message=err,
            confirmation_status="skipped" if status == "skipped_no_config" else "failed",
        )
        return {"ok": False, "status": status, "error": err, "confirmation_status": "skipped"}

    conf_status = "disabled"
    if settings.SEND_CONFIRMATION_EMAIL and email:
        conf_subject, conf_text, conf_html = _render_student_confirmation_email(
            lead_id, name, interest
        )
        _, conf_status, _ = send_email_message(
            to_email=email,
            subject=conf_subject,
            text_body=conf_text,
            html_body=conf_html,
            reply_to=settings.ADMIN_EMAIL,
            lead_id=lead_id,
            email_type="student_confirmation",
        )

    _update_lead_email_status(
        lead_id,
        status,
        error_message=None,
        confirmation_status=conf_status,
    )
    print(f"Email processed for Lead #{lead_id}: admin={status}, student={conf_status}")
    return {
        "ok": True,
        "status": status,
        "error": None,
        "confirmation_status": conf_status,
    }


def resend_lead_email(lead_id: int) -> Dict[str, Any]:
    """Fetches a lead from SQLite and retries its email notification workflow."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM leads WHERE id = ?", (lead_id,))
        row = cursor.fetchone()
    finally:
        conn.close()

    if not row:
        raise ValueError(f"Lead #{lead_id} not found.")

    return send_lead_notification_email(
        lead_id=row["id"],
        name=row["name"],
        email=row["email"],
        phone=row["phone"],
        interest=row["interest"],
        message=row["message"],
    )


def send_test_email(recipient: Optional[str] = None) -> Dict[str, Any]:
    """Sends a diagnostic test email to verify active email configuration."""
    target = recipient or settings.ADMIN_EMAIL
    subject = "Codenixia Email Service Diagnostic Test"
    text_body = (
        "This is a test email from Codenixia AI Assistant.\n\n"
        f"Mode: {settings.EMAIL_MODE}\n"
        f"SMTP Server: {settings.SMTP_SERVER}:{settings.SMTP_PORT}\n"
        f"Sender: {_get_sender_email()}\n"
        f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
    )
    html_body = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #101828; max-width: 520px; padding: 20px; border: 1px solid #D0D5DD; border-radius: 10px;">
      <p style="font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; color: #2F6BFF; margin: 0 0 8px;">Codenixia Diagnostics</p>
      <h2 style="font-size: 18px; margin: 0 0 12px;">Email Service Operational</h2>
      <p style="font-size: 14px; color: #475467; line-height: 1.5; margin: 0;">
        Your Codenixia email pipeline successfully delivered this test message via <strong>{html.escape(settings.EMAIL_MODE)}</strong>.
      </p>
    </div>
    """
    ok, status, err = send_email_message(
        to_email=target,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        lead_id=None,
        email_type="diagnostic_test",
    )
    return {"ok": ok, "status": status, "error": err, "recipient": target}


def get_email_service_status() -> Dict[str, Any]:
    """Returns sanitized email configuration and readiness status."""
    smtp_ok, smtp_reason = is_smtp_configured()
    brevo_ok = is_brevo_configured()
    resend_ok = is_resend_configured()
    webhook_ok = is_webhook_configured()
    mode = (settings.EMAIL_MODE or "smtp").lower()

    on_render_blocked = is_render_environment() and not render_allows_smtp()

    if mode == "brevo":
        effective_provider = "brevo"
        ready = brevo_ok
        reason = None if ready else "BREVO_API_KEY is not configured."
    elif mode == "resend":
        effective_provider = "resend"
        ready = resend_ok
        reason = None if ready else "RESEND_API_KEY is not configured."
    elif mode == "webhook":
        effective_provider = "webhook"
        ready = webhook_ok
        reason = None if ready else "EMAIL_WEBHOOK_URL is not configured."
    elif mode == "outbox":
        effective_provider = "outbox"
        ready = True
        reason = None
    elif mode == "auto":
        if brevo_ok:
            effective_provider = "brevo"
            reason = None
        elif resend_ok:
            effective_provider = "resend"
            reason = None
        elif webhook_ok:
            effective_provider = "webhook"
            reason = None
        elif smtp_ok and not on_render_blocked:
            effective_provider = "smtp"
            reason = None
        else:
            effective_provider = "outbox"
            reason = (
                "Render Free Tier blocks SMTP ports 25/465/587; Auto mode is saving emails to Local Outbox. "
                "Add EMAIL_WEBHOOK_URL, BREVO_API_KEY, or RESEND_API_KEY for live inbox delivery."
                if on_render_blocked
                else smtp_reason
            )
        ready = True
    else:
        effective_provider = "smtp"
        if on_render_blocked:
            ready = False
            reason = (
                "Render Free Tier blocks outbound SMTP ports (25/465/587). "
                "Click Configure and switch Delivery Mode to Webhook (Google Apps Script), Brevo, Resend, or Auto."
            )
        else:
            ready = smtp_ok
            reason = None if smtp_ok else smtp_reason

    return {
        "email_mode": mode,
        "effective_provider": effective_provider,
        "ready": ready,
        "smtp_configured": smtp_ok,
        "brevo_configured": brevo_ok,
        "resend_configured": resend_ok,
        "webhook_configured": webhook_ok,
        "reason": reason,
        "smtp_server": settings.SMTP_SERVER,
        "smtp_port": settings.SMTP_PORT,
        "smtp_user": "" if settings.SMTP_USER in PLACEHOLDER_USERS else settings.SMTP_USER,
        "smtp_password_set": settings.SMTP_PASSWORD not in PLACEHOLDER_PASSWORDS,
        "smtp_use_tls": settings.SMTP_USE_TLS,
        "sender_email": _get_sender_email(),
        "admin_email": settings.ADMIN_EMAIL,
        "email_webhook_url": settings.EMAIL_WEBHOOK_URL,
        "send_confirmation_email": settings.SEND_CONFIRMATION_EMAIL,
        "outbox_dir": str(OUTBOX_DIR),
    }
