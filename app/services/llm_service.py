from pathlib import Path
from typing import Dict, List, Optional
from google import genai
from app.config import settings

BASE_DIR = Path(__file__).resolve().parent.parent.parent
BUSINESS_INFO_PATH = BASE_DIR / "app" / "data" / "business_info.md"


def load_business_info() -> str:
    """Loads the business info markdown file to use as LLM context."""
    if BUSINESS_INFO_PATH.exists():
        with open(BUSINESS_INFO_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return "Codenixia provides professional training in AI, Data Science, Cloud Computing, and DevOps."


def generate_bot_response(
    user_message: str, history: Optional[List[Dict[str, str]]] = None
) -> str:
    """
    Generates a response from Gemini using prompt-based context injection.
    Strictly instructs the bot to answer ONLY from business info,
    otherwise direct the user to the lead form.
    """
    api_key = settings.GEMINI_API_KEY
    if not api_key or api_key in ("your_gemini_api_key_here", "your_api_key_here"):
        return (
            "⚠️ Gemini API key is not configured. Please add a valid GEMINI_API_KEY "
            "in your .env file to enable live AI responses."
        )

    business_context = load_business_info()

    system_instruction = f"""
You are the official Codenixia Assistant.
Here is Codenixia's official business information and course catalog:
---
{business_context}
---

RULES:
1. Answer customer queries strictly based on the provided business information above.
2. Maintain a professional, concise, polite, and helpful tone.
3. If the answer is not present in the business information, do NOT make up facts. Instead, politely inform the user that you don't have that specific detail and suggest they submit their inquiry through the Lead Capture Form so an admissions counselor can assist them within 24 hours.
4. Keep answers clear and concise (under 3 short paragraphs).
"""

    prompt_contents = user_message
    if history:
        transcript_lines = []
        for turn in history[-5:]:
            u = turn.get("user_message", "").strip()
            b = turn.get("bot_reply", "").strip()
            if u:
                transcript_lines.append(f"Student: {u}")
            if b:
                transcript_lines.append(f"Assistant: {b}")
        if transcript_lines:
            prompt_contents = (
                "Recent conversation context:\n"
                + "\n".join(transcript_lines)
                + f"\n\nCurrent Student Question:\n{user_message}"
            )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt_contents,
            config={
                "system_instruction": system_instruction,
                "temperature": 0.2,
            },
        )
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            return (
                "I couldn't generate a complete answer right now. Please submit your details "
                "via our Lead Capture Form and our admissions team will reply within 24 hours."
            )
        return text
    except Exception as exc:
        print(f"LLM Error: {exc}")
        return (
            "I am currently experiencing high traffic or a temporary connection issue. "
            "Please feel free to submit your details via our Lead Form, and our team will get back to you shortly!"
        )
