"""FastAPI backend for the Voice AI Appointment Agent.

Run:  uvicorn app.main:app --reload --port 8000
Then open http://127.0.0.1:8000  (web UI)  or  /docs  (API docs).
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, db

app = FastAPI(title="Voice AI Appointment Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # demo setting; restrict in production
    allow_methods=["*"],
    allow_headers=["*"],
)

db.init_db()


class ChatRequest(BaseModel):
    session_id: str = Field(default="demo", description="One id per user/conversation")
    message: str = Field(..., min_length=1, description="What the user said (typed or from speech-to-text)")


class ChatResponse(BaseModel):
    reply: str
    intent: str
    booking_state: dict
    appointment: dict | None = None


@app.get("/health")
def health():
    return {"status": "ok", "service": "voice-ai-appointment-agent"}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    result = agent.handle_message(req.session_id, req.message)
    result["reply"] = await agent.polish_reply(result["reply"])
    return result


@app.get("/appointments")
def appointments():
    return {"appointments": db.list_appointments()}


@app.post("/reset")
def reset(session_id: str = "demo"):
    agent.reset_session(session_id)
    return {"status": "reset", "session_id": session_id}


# Serve the web UI (frontend/) at "/" — registered last so API routes win.
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND.exists():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
