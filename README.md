# Codenixia AI Business Assistant

An AI-powered admissions assistant and lead-automation web app built with **FastAPI**, **Google Gemini**, **SQLite**, and **Gmail SMTP / Outbox email delivery**, styled in a **Calm SaaS** blue-and-white interface.

---

## Key Features

- **Agentic AI Assistant:** Context-aware Gemini chatbot grounded strictly in `app/data/business_info.md`, featuring multi-turn session history, per-session rate limiting, live thinking telemetry, and a reactive Three.js wireframe orb.
- **Lead Capture & Course Catalog:** Validated inquiry form (`name`, `email`, `phone`, `interest`, `message`) paired with interactive course cards that pre-fill the selected program.
- **Automated Email Pipeline:**
  - Persists every inquiry in SQLite (`leads`) and dispatches background HTML + plain-text emails:
    - **Admin Notification** (with `Reply-To` set to the prospective student's email)
    - **Student Confirmation** (acknowledging the program and 24-hour response SLA)
  - Supports **Live SMTP** (`STARTTLS` port `587` / `SSL` port `465`), **Local Outbox** (`.eml` previews in `app/data/outbox/`), and **Auto** fallback mode.
  - Logs all delivery attempts and diagnostics in `email_logs`.
- **Admin Control Panel (`/admin`):** Password-protected dashboard with KPI cards, email readiness diagnostics, runtime SMTP/Outbox configuration, test email trigger, bulk/per-lead retry, searchable leads & chat transcripts, and CSV export.
- **Calm SaaS UI:** Blue-and-white design (`#101828`, `#2F6BFF`, `#475467`, `#D0D5DD`, `#FFFFFF`) with persistent Light/Dark mode toggle.

---

## System Architecture

```mermaid
graph TD
    User([Visitor / Student]) -->|Calm SaaS UI| Frontend[frontend/]
    Frontend -->|POST /api/chat| Chat[FastAPI Chat Router]
    Frontend -->|POST /api/leads| Leads[FastAPI Leads Router]
    Frontend -->|GET/POST /api/admin/*| Admin[FastAPI Admin Router]

    Chat -->|Context + Session History| LLM[LLM Service]
    LLM -->|Google GenAI SDK| Gemini[Google Gemini API]
    Chat -->|Store Conversation| DB[(SQLite: app/data/assistant.db)]

    Leads -->|Save Lead| DB
    Leads -->|BackgroundTasks| Email[Email Service]
    Email -->|SMTP / Local Outbox| Delivery[Gmail SMTP or .eml Outbox]
    Email -->|Update Status & Logs| DB

    Admin -->|X-Admin-Password| Config[app/config.py]
    Admin -->|Manage Leads, Chats & Emails| DB
```

### Workflow Summary

1. **Chat:** `POST /api/chat` → loads recent session turns + `business_info.md` → Gemini generates grounded reply → saved to `chat_logs`.
2. **Lead Automation:** `POST /api/leads` → Pydantic validation → inserted into `leads` (`pending`) → background task sends admin & student emails → updates `email_status`, `confirmation_status`, and `email_logs`.
3. **Admin Operations:** `/admin` → authenticates via `X-Admin-Password` → inspects metrics, filters leads, exports CSV, previews full chats/emails, tests SMTP, or retries unsent notifications.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI, Uvicorn, Pydantic |
| AI / LLM | Google GenAI SDK (`google-genai`) |
| Database | SQLite (`leads`, `chat_logs`, `email_logs`) |
| Email | Python `smtplib` + MIME (`plain` & `html`) |
| Frontend | HTML5, CSS3, Vanilla JS, Three.js |
| Testing & CI | Pytest, HTTPX, GitHub Actions |
| Deployment | Render (`render.yaml`) |

---

## Project Structure

```text
├── main.py                      # FastAPI app entry point, static UI routes, /health, /generate
├── render.yaml                  # Render web service deployment config
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variable template
├── .github/workflows/ci.yml     # CI pipeline (pytest on push/PR)
├── docs/
│   └── architecture.md          # Architecture notes and diagram
├── app/
│   ├── config.py                # App, Gemini, and SMTP/Outbox settings
│   ├── database.py              # SQLite initialization and schema migrations
│   ├── models.py                # Pydantic request/validation schemas
│   ├── data/
│   │   └── business_info.md     # Official Codenixia courses, pricing, and policies
│   ├── routes/
│   │   ├── chat.py              # /api/chat endpoint
│   │   ├── leads.py             # /api/leads endpoint
│   │   └── admin.py             # /api/admin/* endpoints
│   └── services/
│       ├── llm_service.py       # Gemini prompt injection & fallback logic
│       └── email_service.py     # SMTP/Outbox delivery, logging, test & resend helpers
├── frontend/
│   ├── index.html               # Landing page, catalog, lead form, AI agent drawer
│   ├── admin.html               # Admin dashboard
│   ├── css/style.css            # Calm SaaS theme & dark mode styles
│   └── js/
│       ├── assistant_3d.js      # Three.js reactive wireframe orb
│       ├── chat.js              # Agentic chat UI & telemetry
│       ├── lead.js              # Lead form handler
│       └── admin.js             # Admin dashboard logic & CSV export
└── tests/
    ├── conftest.py              # Temp SQLite & outbox test isolation
    └── test_*.py                # Unit & API integration tests (31 tests)
```

---

## Local Setup

### 1. Clone & Create Virtual Environment

```bash
git clone <your-repo-url>
cd INTERNSHIP
python -m venv venv
```

Activate the environment:
- **Windows:** `venv\Scripts\activate`
- **macOS / Linux:** `source venv/bin/activate`

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

| Variable | Description | Example / Default |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini API key | Required for AI responses |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.5-flash-lite` |
| `PROJECT_NAME` | Application title | `Codenixia AI Assistant` |
| `ADMIN_PASSWORD` | Password for `/admin` | `admin123` |
| `EMAIL_MODE` | `smtp`, `outbox`, or `auto` | `smtp` |
| `SMTP_SERVER` | SMTP host | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP port (`587` STARTTLS, `465` SSL) | `587` |
| `SMTP_USER` | Sender Gmail/SMTP address | `your_email@gmail.com` |
| `SMTP_PASSWORD` | 16-char Google App Password | App password |
| `SMTP_FROM_EMAIL` | Optional sender address override | Defaults to `SMTP_USER` |
| `SMTP_FROM_NAME` | Sender display name | `Codenixia Admissions` |
| `SMTP_USE_TLS` | Enable STARTTLS on non-465 ports | `true` |
| `ADMIN_EMAIL` | Admissions notification recipient | `marvel16com@gmail.com` |
| `SEND_CONFIRMATION_EMAIL` | Auto-reply confirmation to students | `true` |

> **Gmail Note:** Google requires **2-Step Verification** and a **16-character App Password** for `SMTP_PASSWORD` (regular account passwords are rejected by `smtp.gmail.com`). Use `EMAIL_MODE=outbox` or `auto` to test locally without credentials.

### 4. Run the Application

```bash
uvicorn main:app --reload
```

- **Main App:** http://127.0.0.1:8000
- **Admin Panel:** http://127.0.0.1:8000/admin
- **Swagger API Docs:** http://127.0.0.1:8000/docs

---

## API Reference

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/` | Public | Main Codenixia UI |
| `GET` | `/admin` | Public | Admin dashboard UI |
| `GET` | `/health` | Public | Service health check |
| `POST` | `/generate` | Public | Direct Gemini generation |
| `POST` | `/api/chat` | Public | Chatbot query with context & logging |
| `POST` | `/api/leads` | Public | Submit inquiry & trigger background email |
| `POST` | `/api/admin/verify` | `X-Admin-Password` | Validate admin login |
| `GET` | `/api/admin/leads` | `X-Admin-Password` | Fetch captured leads |
| `GET` | `/api/admin/chats` | `X-Admin-Password` | Fetch AI chat logs |
| `GET` | `/api/admin/email-status` | `X-Admin-Password` | Check email pipeline status |
| `GET` | `/api/admin/emails` | `X-Admin-Password` | Fetch email delivery logs |
| `POST` | `/api/admin/test-email` | `X-Admin-Password` | Send diagnostic test email |
| `POST` | `/api/admin/email-config` | `X-Admin-Password` | Update email mode/settings |
| `POST` | `/api/admin/leads/{lead_id}/resend-email` | `X-Admin-Password` | Retry email for a lead |
| `POST` | `/api/admin/leads/resend-pending` | `X-Admin-Password` | Retry all unsent/failed leads |

---

## Testing & CI

Run the full test suite locally:

```bash
python -m pytest -v
```

GitHub Actions (`.github/workflows/ci.yml`) automatically installs dependencies and runs `pytest -v` on every push and pull request to `main` / `master`.

---

## Deployment (Render)

Configured via `render.yaml`:
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Add your environment variables (`GEMINI_API_KEY`, `ADMIN_PASSWORD`, `EMAIL_MODE`, `SMTP_*`, `ADMIN_EMAIL`) in the Render Dashboard.

---

## Scalability & Limitations

- **Current Prototype Scope:** Local SQLite storage (`assistant.db`), in-memory chat rate limiting, and FastAPI `BackgroundTasks` for emails. Free-tier hosting may sleep after inactivity and reset ephemeral container disks on redeploy.
- **Production Upgrade Path:** Migrate SQLite → managed PostgreSQL, `BackgroundTasks` → Celery/Redis worker queue, in-memory rate limiter → Redis, and add vector search (RAG) for larger document sets.
