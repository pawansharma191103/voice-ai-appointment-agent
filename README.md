# 🎙️ Voice AI Appointment Agent

![Python](https://img.shields.io/badge/Python-3.11+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688)
![License](https://img.shields.io/badge/license-MIT-green)
![Status](https://img.shields.io/badge/status-demo%20ready-gold)

A voice assistant that **talks with users, understands intent, and books appointments** for a clinic, salon, or any local business — with conversation memory, a clean web UI, and **zero API cost in demo mode**.

> Speak: *"Book a haircut tomorrow at 4 PM"* → the agent asks your name and mobile number, confirms the booking, saves it, and speaks the confirmation back.

**New here? Read [BLUEPRINT.md](BLUEPRINT.md)** — a simple-language guide to how this project was built, how each part works, and how to extend it.

---

## ✨ Features

- 🎤 **Voice in** — browser Web Speech API (`SpeechRecognition`), no paid STT needed
- 🔊 **Voice out** — `speechSynthesis` spoken replies (toggle on/off)
- 🧠 **Intent detection** — book, cancel, reschedule, pricing, opening hours, greeting, fallback
- 🧩 **Slot filling with memory** — collects name → service → date → time → phone across turns; understands *"tomorrow"*, *"next Friday"*, *"25 December"*, *"4 PM"*, `+91` numbers
- ✅ **Confirmation flow** — never saves a booking without a clear "yes"; checks for slot conflicts
- 🗄️ **SQLite storage** — appointments persist, listed live in the UI
- 🤖 **LLM-optional** — works fully offline in smart rule-based demo mode; add an OpenAI/Groq key and replies get LLM-polished (booking logic stays deterministic, so nothing is hallucinated)
- 🧪 **15 pytest tests** covering intents, extractors, booking and cancel flows

## 🏗️ Architecture

```mermaid
flowchart LR
    U[👤 User speaks] -->|Web Speech API| UI[Web UI<br/>HTML/CSS/JS]
    UI -->|POST /chat| API[FastAPI backend]
    API --> AGENT[Agent brain<br/>intent + slot filling<br/>session memory]
    AGENT --> DB[(SQLite<br/>appointments)]
    AGENT -.optional.-> LLM[OpenAI / Groq<br/>reply polishing]
    API -->|reply + booking state| UI
    UI -->|speechSynthesis| U
```

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Agent | Rule-based intent + slot filling, optional LLM via httpx |
| Database | SQLite (built into Python) |
| Frontend | HTML, CSS, vanilla JavaScript |
| Voice | Web Speech API (recognition + synthesis) |
| Tests | pytest |

## 🚀 Quickstart

Works on Windows, macOS, and Linux. You need Python 3.11+.

```bash
# 1. Go into the project folder
cd voice-ai-appointment-agent

# 2. Create a virtual environment
python -m venv .venv

# 3. Activate it
#    Windows (PowerShell):  .venv\Scripts\Activate.ps1
#    Windows (cmd):         .venv\Scripts\activate.bat
#    macOS / Linux:         source .venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Run the server
uvicorn app.main:app --reload --port 8000
```

Then open **http://127.0.0.1:8000** in Chrome/Edge, tap the 🎤 mic, and say:
*"Book a haircut tomorrow at 4 PM."*

API docs (Swagger): http://127.0.0.1:8000/docs

### Run the tests

```bash
pip install pytest
pytest tests/ -v
```

### Optional: enable LLM reply polishing

Copy `.env.example` to `.env` and set `OPENAI_API_KEY` **or** `GROQ_API_KEY`.
Without a key, everything still works in demo mode.

## 🔌 API Examples

```bash
# Health check
curl http://127.0.0.1:8000/health

# Chat (one session_id per user — this is the conversation memory key)
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "demo1", "message": "Book a haircut tomorrow at 4 PM"}'

curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "demo1", "message": "My name is Pawan Sharma"}'

# List confirmed appointments
curl http://127.0.0.1:8000/appointments
```

Example response:

```json
{
  "reply": "Please share your 10-digit mobile number for the booking confirmation.",
  "intent": "book",
  "booking_state": {
    "slots": {"service": "Haircut", "date": "2026-12-19", "time": "16:00", "name": "Pawan Sharma"},
    "awaiting": "phone",
    "awaiting_confirmation": false,
    "complete": false
  },
  "appointment": null
}
```

## 📁 Project Structure

```
voice-ai-appointment-agent/
├── app/
│   ├── main.py        # FastAPI app: /chat, /appointments, /health, static UI
│   ├── agent.py       # Agent brain: intents, slot filling, session memory
│   └── db.py          # SQLite storage
├── frontend/
│   ├── index.html     # Web UI
│   ├── style.css      # Clean light design, gold/walnut accents
│   └── app.js         # Mic input, spoken replies, chat, booking card
├── tests/
│   └── test_agent.py  # 15 pytest tests
├── BLUEPRINT.md       # How it was built + interview prep
├── requirements.txt
├── .env.example
└── README.md
```

## 🎙️ How the Voice Works

1. **You speak** → the browser's `SpeechRecognition` converts speech to text (free, built into Chrome/Edge).
2. **Text goes to the backend** → `POST /chat` with a `session_id`, so the agent remembers the conversation.
3. **The agent thinks** → detects intent, fills booking slots, asks the next missing question.
4. **Reply comes back** → shown in chat *and* spoken aloud with `speechSynthesis`.

Typing works everywhere; voice input needs Chrome or Edge and mic permission.

## 💬 WhatsApp Confirmation (optional)

Bookings are saved to SQLite with no setup. To also send a real WhatsApp confirmation when a booking is confirmed, connect the free Twilio WhatsApp Sandbox: create a free Twilio account, send the sandbox join code from your phone to +1 415 523 8886 on WhatsApp, then set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and TWILIO_WHATSAPP_FROM=whatsapp:+14155238886 as environment variables (see .env.example). If Twilio is not configured, the agent says so honestly and the booking still saves.

## 🗺️ Roadmap

- [ ] Twilio phone-call integration (real phone number, IVR-style voice agent)
- [x] WhatsApp confirmation on booking (Twilio Sandbox)
- [ ] WhatsApp booking + scheduled reminders (n8n / Twilio)
- [ ] Google Calendar sync with real availability
- [ ] Hindi + Hinglish voice support
- [ ] Admin dashboard for the business
- [ ] Deploy on Render/Railway with PostgreSQL

## 👨‍💻 Author

**Pawan Sharma** — BCA fresher, AI Engineer (Agentic AI, GenAI, RAG, AI automation), Delhi NCR.

- GitHub: [github.com/pawansharma191103](https://github.com/pawansharma191103)
- Portfolio: https://sites.google.com/view/pawansharmaportfolio/full-page-embed

*Built as a showcase project. Demo data only — no real clients or metrics claimed.*
