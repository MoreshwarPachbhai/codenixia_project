from datetime import datetime
from fastapi import APIRouter, BackgroundTasks, HTTPException
from app.database import get_db_connection
from app.models import LeadCreateRequest
from app.services.email_service import get_email_service_status, send_lead_notification_email

router = APIRouter(prefix="/api", tags=["Leads"])


@router.post("/leads", status_code=201)
def create_lead(payload: LeadCreateRequest, background_tasks: BackgroundTasks):
    """
    Handles lead form submissions:
    1. Validates payload using Pydantic.
    2. Saves lead to SQLite database with email_status = 'pending'.
    3. Queues background email notification (admin + student confirmation).
    4. Returns success response immediately.
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO leads (
                name, email, phone, interest, message,
                created_at, email_status, confirmation_status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'pending', 'pending')
            """,
            (
                payload.name,
                payload.email,
                payload.phone,
                payload.interest,
                payload.message,
                timestamp,
            ),
        )
        conn.commit()
        lead_id = cursor.lastrowid
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Database error while saving lead: {exc}"
        )
    finally:
        if conn is not None:
            conn.close()

    background_tasks.add_task(
        send_lead_notification_email,
        lead_id=lead_id,
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        interest=payload.interest,
        message=payload.message,
    )

    email_status_info = get_email_service_status()
    return {
        "status": "success",
        "message": "Lead captured successfully! Our admissions team will respond within 24 hours.",
        "lead_id": lead_id,
        "created_at": timestamp,
        "email_pipeline_ready": email_status_info["ready"],
        "email_mode": email_status_info["email_mode"],
    }
