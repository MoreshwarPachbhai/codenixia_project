import time
from datetime import datetime
from fastapi import APIRouter, HTTPException
from app.models import ChatRequest
from app.services.llm_service import generate_bot_response
from app.database import get_db_connection

router = APIRouter(prefix="/api", tags=["Chat"])

# In-memory rate limiter: minimum 2 seconds between requests per session
RATE_LIMIT_WINDOW = 2.0
RATE_LIMIT_TTL = 3600.0
session_last_request: dict[str, float] = {}


def _prune_rate_limiter(now: float) -> None:
    if len(session_last_request) > 500:
        stale = [k for k, ts in session_last_request.items() if now - ts > RATE_LIMIT_TTL]
        for k in stale:
            session_last_request.pop(k, None)


def _fetch_recent_history(session_id: str, limit: int = 5) -> list[dict[str, str]]:
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT user_message, bot_reply
            FROM chat_logs
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (session_id, limit),
        )
        rows = cursor.fetchall()
        return [
            {"user_message": row["user_message"], "bot_reply": row["bot_reply"]}
            for row in reversed(rows)
        ]
    except Exception as exc:
        print(f"Database history fetch error: {exc}")
        return []
    finally:
        if conn is not None:
            conn.close()


@router.post("/chat")
def chat_endpoint(payload: ChatRequest):
    """
    Handles user chat messages:
    1. Enforces basic per-session rate limiting.
    2. Loads recent session history and calls LLM service with business context.
    3. Logs chat interaction to SQLite database.
    4. Returns AI reply.
    """
    session_id = payload.session_id
    current_time = time.time()
    _prune_rate_limiter(current_time)

    # 1. Rate Limiting Check
    if session_id in session_last_request:
        elapsed = current_time - session_last_request[session_id]
        if elapsed < RATE_LIMIT_WINDOW:
            raise HTTPException(
                status_code=429,
                detail="Please wait a moment before sending another message.",
            )

    session_last_request[session_id] = current_time

    # 2. Generate AI Bot Response (with recent conversation history)
    recent_history = _fetch_recent_history(session_id, limit=5)
    try:
        bot_reply = generate_bot_response(payload.message, history=recent_history)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"LLM generation failed: {exc}")

    # 3. Save Chat Log to SQLite
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO chat_logs (session_id, user_message, bot_reply, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, payload.message, bot_reply, timestamp),
        )
        conn.commit()
    except Exception as db_err:
        print(f"Database logging error: {db_err}")
    finally:
        if conn is not None:
            conn.close()

    return {
        "session_id": session_id,
        "user_message": payload.message,
        "bot_reply": bot_reply,
        "created_at": timestamp,
    }
