# Codenixia AI Business Assistant

> An AI-powered admissions assistant with a Gemini chatbot, lead capture, automated SMTP/Outbox email workflow, and admin dashboard — styled with a Calm SaaS blue-and-white UI.

## Features

| Module | Implementation |
|---|---|
| Agentic AI Chatbot | Gemini answers strictly from `app/data/business_info.md` with multi-turn session history, rate limiting, and fallback handling; interactive Three.js orb with live thinking states |
| Lead Capture | Validated inquiry form (`name`, `email`, `phone`, `interest`, `message`) with course pre-selection and duplicate-submit protection |
| Data Storage | SQLite (`app/data/assistant.db`) with `leads`, `chat_logs`, and `email_logs` tables |
| Email Automation | Form submit → DB save → background task sends HTML + plain-text admin alert (`Reply-To` student) and student confirmation → updates `email_status`, `confirmation_status`, and `email_error` |
| Email Delivery Modes | Supports live `smtp` (STARTTLS 587, SSL 465, or local relay), `outbox` (local `.eml` files in `app/data/outbox/`), and `auto` fallback |
| Admin Dashboard | Protected `/admin` panel with KPI cards, email diagnostics/config/test/resend controls, searchable leads table, email delivery logs, full chat transcript modal, and CSV export |
| UI & Theme | Calm SaaS palette (`#101828`, `#2F6BFF`, `#475467`, `#D0D5DD`, `#FFFFFF`) with light and dark theme toggle |

## Architecture

```mermaid
graph TD
    User([Visitor / Student]) -->|Calm SaaS Web UI| Frontend[frontend/]
    Frontend -->|POST /api/chat| ChatRoute[FastAPI Chat Router]
    Frontend -->|POST /api/leads| LeadRoute[FastAPI Leads Router]
    Frontend -->|GET/POST /api/admin/*| AdminRoute[FastAPI Admin Router]

    ChatRoute -->|Load business_info.md + History| LLMService[LLM Service]
    LLMService -->|Google GenAI SDK| GeminiAPI[Google Gemini API]
    ChatRoute -->|Save Chat Log| SQLite[(SQLite: app/data/assistant.db)]

    LeadRoute -->|Insert Lead| SQLite
    LeadRoute -->|BackgroundTasks| EmailService[Email Service]
    EmailService -->|SMTP or Local Outbox| Delivery[Gmail SMTP / Outbox .eml]
    EmailService -->|Update Status & Email Logs| SQLite

    AdminRoute -->|Verify X-Admin-Password| Settings[app/config.py]
    AdminRoute -->|Manage Leads, Emails & Chats| SQLite
```

See [docs/architecture.md](docs/architecture.md) for component details.

**Data flow:**
1. Visitor sends a message → `/api/chat` → recent session history + `app/data/business_info.md` → Gemini → reply returned & logged in `chat_logs`.
2. Visitor submits the Lead Capture Form → validated via Pydantic → saved to `leads` → background task sends admin notification + student confirmation email → status logged to `leads` and `email_logs`.
3. Admin signs into `/admin` → manages leads, inspects email/chat logs, exports CSV, tests SMTP, or retries unsent notifications.

## Automation Workflow

`Form Submit` → `Pydantic Validation` → `SQLite Insert (pending)` → `Background Email Task (Admin + Student)` → `Status Update (sent / sent_outbox / failed / skipped_no_config)` → `Visible & Retryable in /admin`

## Tech Stack

| Area | Technology | Purpose |
|---|---|---|
| Backend | FastAPI | REST API, Pydantic validation, `BackgroundTasks`, OpenAPI docs |
| LLM | Google GenAI SDK (`google-genai`) | Context-grounded Gemini responses |
| Database | SQLite | Zero-setup local storage (`leads`, `chat_logs`, `email_logs`) |
| Frontend | HTML5, CSS3, Vanilla JS, Three.js | Calm SaaS UI, dark/light theme, reactive 3D assistant orb |
| Email | `smtplib` / MIME (`plain` + `html`) | Gmail SMTP (`STARTTLS`/`SSL`) and local `.eml` Outbox mode |
| Hosting | Render (`render.yaml`) | Web service deployment |
| CI | GitHub Actions | Automated `pytest -v` test suite on push and PR |

## Project Structure

```text
.
├── main.py                      # FastAPI entry point, static serving, /health, /generate
├── render.yaml                  # Render deployment configuration
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variable template
├── .github/workflows/ci.yml     # GitHub Actions CI workflow
├── docs/
│   └── architecture.md          # System architecture overview and diagram
├── app/
│   ├── config.py                # Environment-backed application and SMTP settings
│   ├── database.py              # SQLite connection, schema init, and column migrations
│   ├── models.py                # Pydantic request and validation schemas
│   ├── data/
│   │   └── business_info.md     # Official Codenixia catalog, fees, and policies for LLM
│   ├── routes/
│   │   ├── chat.py              # /api/chat endpoint with rate limiting and session history
│   │   ├── leads.py             # /api/leads endpoint with background email task
│   │   └── admin.py             # /api/admin/* endpoints for leads, chats, and email controls
│   └── services/
│       ├── llm_service.py       # Gemini prompt injection and fallback handling
│       └── email_service.py     # SMTP/Outbox delivery, logging, test & resend helpers
├── frontend/
│   ├── index.html               # Landing page, course catalog, lead form, AI agent drawer
│   ├── admin.html               # Admin dashboard for leads, email logs, and chat logs
│   ├── css/style.css            # Calm SaaS blue-and-white theme + dark mode styles
│   └── js/
│       ├── assistant_3d.js      # Three.js reactive wireframe orb
│       ├── chat.js              # Agentic chat UI, telemetry states, and session tracking
│       ├── lead.js              # Lead form submission and validation feedback
│       └── admin.js             # Admin auth, filtering, CSV export, email tools, modals
└── tests/
    ├── conftest.py              # Isolates tests to temporary SQLite DB and outbox folders
    ├── test_admin.py            # Admin auth and query endpoint tests
    ├── test_app.py              # Core API integration tests
    ├── test_chat.py             # Chat endpoint tests
    ├── test_database.py         # SQLite initialization tests
    ├── test_email_service.py    # Email unconfigured skip-state test
    ├── test_leads.py            # Lead creation persistence tests
    ├── test_llm_service.py      # Knowledge base loading and missing-key tests
    ├── test_main.py             # Root, health, and /generate tests
    ├── test_models.py           # Pydantic schema validation tests
    └── test_workflow.py         # SMTP/SSL/Outbox, resend, UI & palette tests
```

## Setup (Local)

1. Clone the repository and enter the project directory:
   ```bash
   git clone <repo-url>
   cd INTERNSHIP
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and fill in your values.
5. Start the FastAPI server:
   ```bash
   uvicorn main:app --reload
   ```
6. Open `http://127.0.0.1:8000` (and `http://127.0.0.1:8000/admin` for the Admin Dashboard).

## Configuration

| Variable | Description | Default / Example |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini API key from Google AI Studio | Required for live AI chat |
| `GEMINI_MODEL` | Gemini model identifier | `gemini-3.5-flash-lite` |
| `PROJECT_NAME` | FastAPI application title | `Codenixia AI Assistant` |
| `ADMIN_PASSWORD` | Password required for `/admin` and `/api/admin/*` | `admin123` |
| `EMAIL_MODE` | `smtp`, `outbox`, or `auto` (`auto` falls back to local `.eml` if SMTP is unconfigured) | `smtp` |
| `SMTP_SERVER` | Outgoing SMTP host | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP port (`587` STARTTLS, `465` SSL) | `587` |
| `SMTP_USER` | Sender SMTP/Gmail username | Your Gmail address |
| `SMTP_PASSWORD` | 16-character Google App Password (Security → 2-Step Verification → App passwords) | App password |
| `SMTP_FROM_EMAIL` | Optional sender address override | Defaults to `SMTP_USER` |
| `SMTP_FROM_NAME` | Display name on outgoing emails | `Codenixia Admissions` |
| `SMTP_USE_TLS` | Enable STARTTLS on non-465 ports | `true` |
| `ADMIN_EMAIL` | Recipient for new lead notifications | `marvel16com@gmail.com` |
| `SEND_CONFIRMATION_EMAIL` | Send automated confirmation email to the student | `true` |

## Usage

- **Visitor:** Browse Codenixia courses, certification, and admissions FAQ; open **Ask Codenixia AI** in the bottom-right corner for instant Q&A; submit the Lead Capture Form (or click **Select program →** on any course card).
- **Admin:** Visit `/admin`, sign in with `ADMIN_PASSWORD`, inspect KPI stats, filter/export leads, view full chat transcripts, inspect `Email Delivery Logs`, run **Send Test Email**, update email settings under **Configure**, or click **Retry Unsent** / **Resend**.

## API Endpoints

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/` | Serve main Codenixia web UI |
| `GET` | `/admin` | Serve Admin Control Panel UI |
| `GET` | `/health` | Health check |
| `POST` | `/generate` | Direct Gemini text generation |
| `POST` | `/api/chat` | Chatbot reply with session context and logging |
| `POST` | `/api/leads` | Capture lead and queue background email delivery |
| `POST` | `/api/admin/verify` | Verify `X-Admin-Password` header |
| `GET` | `/api/admin/leads` | List captured leads (auth) |
| `GET` | `/api/admin/chats` | List chat logs (auth) |
| `GET` | `/api/admin/email-status` | Get sanitized SMTP/Outbox readiness status (auth) |
| `GET` | `/api/admin/emails` | List email delivery logs (auth) |
| `POST` | `/api/admin/test-email` | Send diagnostic test email (auth) |
| `POST` | `/api/admin/email-config` | Update email settings / mode (auth) |
| `POST` | `/api/admin/leads/{lead_id}/resend-email` | Retry email delivery for a specific lead (auth) |
| `POST` | `/api/admin/leads/resend-pending` | Retry all unsent or failed lead emails (auth) |

Interactive Swagger documentation is available at `/docs`.

## Deployment (Render)

Configured in [render.yaml](render.yaml):
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Environment variables:** Set `GEMINI_API_KEY`, `GEMINI_MODEL`, `ADMIN_PASSWORD`, `EMAIL_MODE`, `SMTP_USER`, `SMTP_PASSWORD`, and `ADMIN_EMAIL` in the Render dashboard.
- Auto-deploys on push to `main`.

## Testing & CI

Run the full test suite locally:

```bash
python -m pytest -v
```

GitHub Actions (`.github/workflows/ci.yml`) installs `requirements.txt` on Python 3.11 and runs `pytest -v` on every push and pull request to `main` / `master`.

## Scalability & Production Considerations

| Concern | Current | Production Plan |
|---|---|---|
| Database | Local SQLite (`app/data/assistant.db`) | Managed PostgreSQL |
| Load balancing | Single Uvicorn process / Render managed proxy | Multiple stateless workers behind a load balancer |
| Email | FastAPI `BackgroundTasks` | Persistent job queue (Celery / Dramatiq + Redis) |
| Rate limiting | In-memory session timestamp map | Redis-backed sliding window limiter |
| Monitoring | `/health` endpoint and `email_logs` table | Structured logging + Prometheus / Grafana |

## Known Limitations

- Free-tier hosting instances sleep after inactivity, causing a cold start on the first request.
- Ephemeral container filesystems on free hosting reset local SQLite files on redeploy (email notifications serve as an external lead record).
- Free-tier Gemini API keys are subject to upstream rate limits.

## Future Improvements

- Managed PostgreSQL database with Alembic migrations
- Vector search / RAG for larger multi-document knowledge bases
- Multi-language chat support and analytics charts in `/admin`
