import os
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import errors
from pydantic import BaseModel, Field

from app.config import settings
from app.database import init_db
from app.routes import admin, chat, leads

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"

load_dotenv(dotenv_path=BASE_DIR / ".env")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initializes database tables on startup."""
    init_db()
    yield


app = FastAPI(title=settings.PROJECT_NAME, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

# Include API Routers
app.include_router(chat.router)
app.include_router(leads.router)
app.include_router(admin.router)


@app.get("/", response_class=HTMLResponse, tags=["Frontend"])
def serve_index():
    """Serves the main application UI."""
    html_path = FRONTEND_DIR / "index.html"
    if html_path.exists():
        with open(html_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Frontend index.html not found</h1>"


@app.get("/admin", response_class=HTMLResponse, tags=["Frontend"])
def serve_admin():
    """Serves the admin dashboard UI."""
    html_path = FRONTEND_DIR / "admin.html"
    if html_path.exists():
        with open(html_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Admin html not found</h1>"


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint to verify server status."""
    return {"status": "ok", "app": settings.PROJECT_NAME}


class GenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Prompt for the GenAI model")
    model: str = Field(
        default="gemini-3.5-flash-lite", description="Gemini model to use"
    )


class GenerateResponse(BaseModel):
    text: str
    model: str


@app.post("/generate", response_model=GenerateResponse)
def generate_content(req: GenerateRequest):
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500, detail="Gemini API key not configured in environment."
        )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=req.model,
            contents=req.prompt,
        )
        return GenerateResponse(text=response.text, model=req.model)
    except errors.APIError as e:
        raise HTTPException(status_code=502, detail=f"Gemini API error: {e.message}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
