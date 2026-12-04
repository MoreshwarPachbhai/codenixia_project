# Codenixia AI Business Assistant

An AI-powered admissions assistant and lead-automation web app built with **FastAPI**, **Google Gemini**, **Neon PostgreSQL / SQLite**, and **HTTPS (Webhook, Brevo, Resend) + SMTP / Outbox email delivery**, styled in a **Calm SaaS** blue-and-white interface.

---

## Key Features

- **Agentic AI Assistant:** Context-aware Gemini chatbot grounded strictly in `app/data/business_info.md`, featuring multi-turn session history, per-session rate limiting, live thinking telemetry, and a reactive Three.js wireframe orb.
- **Lead Capture & Course Catalog:** Validated inquiry form (`name`, `email`, strict 10-digit `phone`, `interest`, `message`), course-card pre-fill, and a confirmation pop-up modal (`"Email forwarded successfully. Please check your spam folder."`).
- **Dual Database Persistence (`Neon PostgreSQL` + `SQLite`):**
  - Connects to **Neon PostgreSQL** automatically via `DATABASE_URL` (`psycopg[binary]`) for persistent cloud storage across Render restarts and redeploys.
  - Automatically falls back to local **SQLite** (`app/data/assistant.db`) when `DATABASE_URL` is unset.
  - Stores `leads`, `chat_logs`, and `email_logs` tables.
- **Render-Compatible Email Automation:**
  - Supports **HTTPS (port 443)** delivery modes that work on Render Free Tier: **`webhook`** (Google Apps Script `MailApp`), **`brevo`**, and **`resend`**.
  - Supports IPv4-first **`smtp`** (`STARTTLS` port `587` / `SSL` port `465`), **`outbox`** (local `.eml` files in `app/data/outbox/`), and **`auto`** mode (HTTPS providers → SMTP → Outbox fallback).
  - Sends admin lead alerts (`Reply-To` student) and spam-minimized student confirmation emails in the background.
- **Admin Control Panel (`/admin`):** Password-protected dashboard with KPI cards, clean email status indicator, runtime provider/webhook configuration (with 1-click **Copy Apps Script** helper), test email trigger, bulk/per-lead retry, searchable leads & chat transcripts, email delivery logs, and CSV export.
- **Calm SaaS UI:** Blue-and-white palette (`#101828`, `#2F6BFF`, `#475467`, `#D0D5DD`, `#FFFFFF`) with persistent Light/Dark mode toggle.

---

## System Architecture

```mermaid
graph TD
    User([Visitor / Student]) -->|Calm SaaS Web UI| Frontend[frontend/]
    Frontend -->|POST /api/chat| Chat[FastAPI Chat Router]
    Frontend -->|POST /api/leads| Leads[FastAPI Leads Router]
    Frontend -->|GET/POST /api/admin/*| Admin[FastAPI Admin Router]

    Chat -->|Context + Session History| LLM[LLM Service]
    LLM -->|Google GenAI SDK| Gemini[Google Gemini API]
    Chat -->|Store Conversation| DBAdapter[app/database.py Adapter]

    Leads -->|Validate 10-digit Phone & Save Lead| DBAdapter
    Leads -->|BackgroundTasks| Email[Email Service]
    Email -->|HTTPS 443: Webhook / Brevo / Resend| HTTPSMail[Apps Script / Brevo / Resend]
    Email -->|IPv4 SMTP or Local Outbox| LocalMail[Gmail SMTP / .eml Outbox]
    Email -->|Update Status & Logs| DBAdapter

    DBAdapter -->|DATABASE_URL set| Neon[(Neon PostgreSQL)]
    DBAdapter -->|Local / Default| SQLite[(SQLite: assistant.db)]

    Admin -->|X-Admin-Password| Config[app/config.py]
    Admin -->|Manage Leads, Chats & Emails| DBAdapter
```

See [docs/architecture.md](docs/architecture.md) for detailed layer breakdown.

### Workflow Summary

1. **Chat:** `POST /api/chat` → loads recent session turns + `app/data/business_info.md` → Gemini generates grounded reply → persisted to `chat_logs`.
2. **Lead Automation:** `POST /api/leads` → Pydantic validates required fields & strict 10-digit phone → inserted into `leads` (`pending`) → background task dispatches admin & student emails via active mode → updates `email_status`, `confirmation_status`, `email_error`, and `email_logs` → confirmation modal shown in UI.
3. **Admin Operations:** `/admin` → authenticates via `X-Admin-Password` → inspects KPIs, filters/exports leads, views full chat/email modals, configures email providers, sends test emails, or retries unsent notifications.

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend | FastAPI, Uvicorn, Pydantic | REST API, validation, `BackgroundTasks`, OpenAPI `/docs` |
| AI / LLM | Google GenAI SDK (`google-genai`) | Context-grounded Gemini responses |
| Database | Neon PostgreSQL (`psycopg[binary]`) & SQLite | Persistent cloud Postgres when `DATABASE_URL` is set; zero-setup SQLite locally |
| Email | `httpx` (Webhook / Brevo / Resend) & `smtplib` | Port-443 HTTPS delivery for Render Free Tier + IPv4 SMTP & `.eml` Outbox |
| Frontend | HTML5, CSS3, Vanilla JS, Three.js | Calm SaaS UI, Light/Dark theme, reactive 3D assistant orb |
| Testing & CI | Pytest (`pytest.ini`), HTTPX, GitHub Actions | 40 unit & API integration tests |
| Deployment | Render (`render.yaml`) | Web service with `/health` check & proxy headers |

---

## Project Structure

```text
├── main.py                      # FastAPI entry point, static UI routes, /health, /generate
├── pytest.ini                   # Pytest pythonpath and testpaths config
├── render.yaml                  # Render web service deployment config
├── requirements.txt             # Python dependencies (incl. psycopg[binary])
├── .github/workflows/ci.yml     # CI pipeline (python -m pytest -v on push/PR)
├── docs/
│   └── architecture.md          # System architecture diagram and layer overview
├── app/
│   ├── config.py                # App, Gemini, Render-aware email, and DB settings
│   ├── database.py              # Dual Neon Postgres / SQLite adapter & schema init
│   ├── models.py                # Pydantic schemas (incl. strict 10-digit phone validation)
│   ├── data/
│   │   └── business_info.md     # Official Codenixia courses, pricing, and policies
│   ├── routes/
│   │   ├── chat.py              # /api/chat endpoint with rate limit & session history
│   │   ├── leads.py             # /api/leads endpoint with background email task
│   │   └── admin.py             # /api/admin/* endpoints for leads, chats & email controls
│   └── services/
│       ├── llm_service.py       # Gemini prompt injection & fallback logic
│       └── email_service.py     # Webhook/Brevo/Resend/SMTP/Outbox delivery & logging
├── frontend/
│   ├── index.html               # Landing page, catalog, lead form, confirmation modal, AI drawer
│   ├── admin.html               # Admin dashboard
│   ├── css/style.css            # Calm SaaS palette & dark mode styles
│   └── js/
│       ├── assistant_3d.js      # Three.js reactive wireframe orb
│       ├── chat.js              # Agentic chat UI & telemetry
│       ├── lead.js              # Lead form handler, 10-digit phone guard & popup modal
│       └── admin.js             # Admin auth, filtering, CSV export, email tools & modals
└── tests/
    ├── conftest.py              # Isolates tests to temp SQLite DB & outbox (clears DATABASE_URL)
    └── test_*.py                # Unit & API integration test suite (40 tests)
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

### 3. Configure `.env`

Create a `.env` file in the project root:

| Variable | Description | Example / Default |
|---|---|---|
| `GEMINI_API_KEY` | Google Gemini API key | Required for live AI chat |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.5-flash-lite` |
| `PROJECT_NAME` | Application title | `Codenixia AI Assistant` |
| `ADMIN_PASSWORD` | Password for `/admin` | `admin123` |
| `DATABASE_URL` | Optional Neon PostgreSQL URL (omit for local SQLite) | `postgresql://...?sslmode=require` |
| `EMAIL_MODE` | `auto`, `webhook`, `brevo`, `resend`, `smtp`, or `outbox` | `smtp` locally (`auto` on Render) |
| `EMAIL_WEBHOOK_URL` | Google Apps Script Web App `/exec` URL (for `webhook` mode) | `https://script.google.com/macros/s/.../exec` |
| `BREVO_API_KEY` | Brevo API key (for `brevo` mode) | Optional |
| `RESEND_API_KEY` | Resend API key (for `resend` mode) | Optional |
| `SMTP_SERVER` | SMTP host | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP port (`587` STARTTLS, `465` SSL) | `587` |
| `SMTP_USER` | Sender Gmail/SMTP address | Your Gmail address |
| `SMTP_PASSWORD` | 16-char Google App Password | App password |
| `SMTP_FROM_EMAIL` | Sender address override | `marvel16com@gmail.com` |
| `SMTP_FROM_NAME` | Sender display name | `Codenixia Admissions` |
| `SMTP_USE_TLS` | Enable STARTTLS on non-465 ports | `true` |
| `ADMIN_EMAIL` | Admissions notification recipient | `marvel16com@gmail.com` |
| `SEND_CONFIRMATION_EMAIL` | Send automated confirmation email to students | `true` |

### 4. Run Locally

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
| `POST` | `/api/chat` | Public | Chatbot query with session context & logging |
| `POST` | `/api/leads` | Public | Submit inquiry (10-digit phone validated) & queue email |
| `POST` | `/api/admin/verify` | `X-Admin-Password` | Validate admin login |
| `GET` | `/api/admin/leads` | `X-Admin-Password` | Fetch captured leads |
| `GET` | `/api/admin/chats` | `X-Admin-Password` | Fetch AI chat logs |
| `GET` | `/api/admin/email-status` | `X-Admin-Password` | Check email pipeline readiness |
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

GitHub Actions (`.github/workflows/ci.yml`) installs `requirements.txt` on Python 3.11 and runs `python -m pytest -v` on every push and pull request to `main` / `master`.

---

## Deployment (Render + Neon)

Configured via `render.yaml`:
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips "*"`
- **Health Check:** `/health`
- Set `GEMINI_API_KEY`, `ADMIN_PASSWORD`, `DATABASE_URL` (Neon Postgres), `EMAIL_MODE` (`webhook` or `brevo`), `EMAIL_WEBHOOK_URL` / `BREVO_API_KEY`, and `ADMIN_EMAIL` in the **Render Dashboard → Environment**.
  *(Render Free Tier blocks outbound SMTP ports `25/465/587`, so HTTPS delivery via `webhook`, `brevo`, or `resend` is used in production.)*
