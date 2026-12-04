# Codenixia AI Assistant - System Architecture

## System Data Flow

```mermaid
graph TD
    User([Visitor / Student]) -->|Calm SaaS Web UI| Frontend[frontend/]
    Frontend -->|POST /api/chat| ChatRoute[FastAPI Chat Router]
    Frontend -->|POST /api/leads| LeadRoute[FastAPI Leads Router]
    Frontend -->|GET/POST /api/admin/*| AdminRoute[FastAPI Admin Router]

    ChatRoute -->|Load business_info.md + Session History| LLMService[LLM Service]
    LLMService -->|Google GenAI SDK| GeminiAPI[Google Gemini API]
    ChatRoute -->|Save Chat Log| DBAdapter[app/database.py Dual DB Adapter]

    LeadRoute -->|Validate & Insert Lead| DBAdapter
    LeadRoute -->|FastAPI BackgroundTasks| EmailService[Email Service]
    EmailService -->|HTTPS 443: Webhook / Brevo / Resend| HTTPSMail[Apps Script / Brevo / Resend]
    EmailService -->|IPv4 SMTP or Local Outbox| LocalMail[Gmail SMTP / Outbox .eml]
    EmailService -->|Update Lead Status & Email Logs| DBAdapter

    DBAdapter -->|DATABASE_URL configured| NeonDB[(Neon PostgreSQL)]
    DBAdapter -->|Default / Local Dev| SQLiteDB[(SQLite: app/data/assistant.db)]

    AdminRoute -->|Verify X-Admin-Password| Settings[app/config.py]
    AdminRoute -->|Manage Leads, Chats & Email Config| DBAdapter
```

## Architectural Layers

1. **Presentation Layer (`frontend/`):**
   - `index.html`, `admin.html`, `css/style.css`, and modular vanilla JS (`assistant_3d.js`, `chat.js`, `lead.js`, `admin.js`).
   - Styled with the **Calm SaaS** blue-and-white palette (`#101828`, `#2F6BFF`, `#475467`, `#D0D5DD`, `#FFFFFF`) and Light/Dark theme persistence.
   - Features an agentic floating chat drawer with a reactive Three.js wireframe orb, live thinking telemetry, strict 10-digit client-side phone enforcement, confirmation modal pop-up, and XSS-safe admin tables.

2. **API & Routing Layer (`main.py`, `app/routes/`, `app/models.py`):**
   - `main.py`: FastAPI lifespan startup (`init_db()`), static file serving, `/health`, and `/generate`.
   - `chat.py`: Per-session rate limiting, recent conversation history retrieval, Gemini invocation, and safe chat logging.
   - `leads.py`: Strict Pydantic validation (including exact 10-digit phone numbers via `LeadCreateRequest`), database persistence, and `BackgroundTasks` email dispatch.
   - `admin.py`: Constant-time `X-Admin-Password` verification (`hmac.compare_digest`) protecting lead, chat, and email management endpoints (`/api/admin/*`).

3. **Business Logic & Services Layer (`app/services/`):**
   - `llm_service.py`: Context injection from `app/data/business_info.md` with multi-turn session history, strict grounding rules, and graceful fallbacks.
   - `email_service.py`: Render-aware multi-provider email pipeline supporting HTTPS port-443 providers (`webhook`, `brevo`, `resend`), IPv4-first `smtp` (`STARTTLS`/`SSL`), local `.eml` `outbox`, and `auto` fallback, with `email_logs` tracking, diagnostic test emails, and spam-minimized templates.

4. **Data Persistence Layer (`app/database.py`):**
   - Unified dual-database adapter supporting **Neon PostgreSQL** (`psycopg[binary]`, `SERIAL PRIMARY KEY`, `?` → `%s` translation, `INSERT ... RETURNING id`) when `DATABASE_URL` is set, and **SQLite** (`app/data/assistant.db`) locally or during pytest runs (`tests/conftest.py`).
   - Manages three relational tables: `leads`, `chat_logs`, and `email_logs`.
