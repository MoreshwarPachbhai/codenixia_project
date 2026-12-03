# Codenixia AI Assistant - System Architecture

## System Data Flow

```mermaid
graph TD
    User([User / Student]) -->|Minimalist Web UI| Frontend[Frontend / static/]
    Frontend -->|POST /api/chat| ChatRoute[FastAPI Chat Router]
    Frontend -->|POST /api/leads| LeadRoute[FastAPI Leads Router]
    Frontend -->|GET/POST /api/admin/*| AdminRoute[FastAPI Admin Router]

    ChatRoute -->|Load business_info.md + History| LLMService[LLM Service]
    LLMService -->|Google GenAI SDK| GeminiAPI[Google Gemini API]
    ChatRoute -->|Save Chat Log| SQLite[(SQLite Database: assistant.db)]

    LeadRoute -->|Insert Lead (pending)| SQLite
    LeadRoute -->|BackgroundTasks| EmailService[Email Service]
    EmailService -->|SMTP or Local Outbox| Delivery[SMTP Server / Outbox .eml]
    EmailService -->|Log & Update Status| SQLite

    AdminRoute -->|Verify X-Admin-Password| Settings[Environment Config]
    AdminRoute -->|Manage Leads, Emails & Chats| SQLite
```

## Architectural Components

1. **Presentation Layer:** Clean minimalist HTML5, CSS3, and modular vanilla JavaScript served by FastAPI (`index.html` and `admin.html`). Includes a subtle floating Codenixia Assistant drawer with Three.js wireframe orb.
2. **API & Routing Layer:** FastAPI routers (`chat.py`, `leads.py`, `admin.py`) handling validation via Pydantic, rate limiting, and admin authentication.
3. **Business Logic & Services Layer:**
   - `llm_service.py`: Context injection from `app/data/business_info.md` plus recent session history and hallucination guardrails.
   - `email_service.py`: Background SMTP (STARTTLS / SSL / Local SMTP) and Local Outbox `.eml` delivery for both admin notifications and student confirmations, with delivery logging and retry support.
4. **Data Persistence Layer:** SQLite (`app/data/assistant.db`) storing `leads`, `chat_logs`, and `email_logs`.
