# 🗺️ BLUEPRINT — How the Voice AI Appointment Agent Was Made

A simple-language, step-by-step guide for **Vayu** — how this project works,
why each part was chosen, how to extend it, and how to explain it in interviews.

---

## 1. The idea in one line

> A user **speaks** to a web page → the page sends text to a Python backend →
> an "agent brain" understands what they want and collects booking details
> one question at a time → the appointment is saved → the page **speaks the reply back**.

That's it. Everything else is details.

---

## 2. Architecture diagram

### Mermaid (GitHub renders this as a picture)

```mermaid
flowchart TD
    A[🎤 User speaks] --> B[Browser: SpeechRecognition<br/>speech → text]
    B --> C[Frontend app.js<br/>POST /chat + session_id]
    C --> D[FastAPI backend<br/>app/main.py]
    D --> E[Agent brain<br/>app/agent.py<br/>intent + slot filling + memory]
    E --> F[(SQLite<br/>app/db.py)]
    E -.->|only if API key set| G[LLM: OpenAI / Groq<br/>polishes reply wording]
    D --> H[JSON reply + booking state]
    H --> I[Frontend shows chat bubble<br/>+ booking summary card]
    H --> J[🔊 speechSynthesis<br/>speaks the reply]
```

### ASCII version (same thing, plain text)

```
  USER speaks
      │
      ▼
┌─────────────────────────────┐
│  BROWSER (frontend/)        │
│  SpeechRecognition: voice→text│
│  speechSynthesis: text→voice │
│  Chat UI + booking card     │
└──────────────┬──────────────┘
               │  POST /chat  {session_id, message}
               ▼
┌─────────────────────────────┐
│  FASTAPI BACKEND (app/)     │
│  main.py  → routes          │
│  agent.py → the brain       │
│  db.py    → SQLite storage  │
└──────────────┬──────────────┘
               │
       ┌───────┴────────┐
       ▼                ▼
  appointments.db   (optional) LLM API
  (SQLite file)     reply polishing only
```

---

## 3. Component by component

### 3.1 Frontend voice layer — `frontend/`
- **`index.html`** — the page structure: chat area, mic button, text box,
  booking summary card, appointments list.
- **`style.css`** — clean light design with gold + walnut-brown accents.
- **`app.js`** — the logic:
  - **Voice in:** `SpeechRecognition` (Web Speech API). Free, built into
    Chrome/Edge. User taps 🎤, speaks, browser gives us text.
  - **Voice out:** `speechSynthesis`. We pass the agent's reply text and the
    browser speaks it. A checkbox lets the user mute it.
  - **Session id:** generated once per page load (`web-abc123`). This is how
    the backend knows "these messages belong to the same conversation."
  - Sends each message to `POST /chat`, renders the reply bubble, updates the
    booking summary card from `booking_state`, refreshes the appointments list
    after a confirmed booking.

**Why no React?** For a showcase demo, vanilla JS keeps it simple, fast to
explain, and anyone can run it with zero build step.

### 3.2 FastAPI backend — `app/main.py`
- `POST /chat` — receives `{session_id, message}`, returns
  `{reply, intent, booking_state, appointment}`.
- `GET /appointments` — all confirmed appointments (for the UI list).
- `GET /health` — simple "server is alive" check.
- `POST /reset` — clears a session's memory (useful in demos).
- **CORS enabled** so the frontend can call the API during development.
- **Static mount** serves `frontend/` at `/`, so one command runs everything.
- **Pydantic models** validate input — empty messages are rejected automatically.

**Why FastAPI?** Modern Python, automatic Swagger docs at `/docs`, fast to
write, and it's what AI/automation job descriptions ask for.

### 3.3 Agent brain — `app/agent.py` (the heart)
Two jobs:

**a) Intent detection** — *what does the user want?*
Keyword/regex rules classify each message into: `book`, `cancel`,
`reschedule`, `pricing`, `hours`, `greeting`, or `fallback`.
Example: "How much is a facial?" → `pricing`. "Cancel my appointment" → `cancel`.

**b) Slot filling** — *collect the booking details.*
A booking needs 5 **slots**: `name, service, date, time, phone`.
The agent fills whatever it can from each message (say "haircut tomorrow
4 PM" and 3 slots fill at once), then asks only for the next missing one.
Smart extractors understand:
- Dates: *today, tomorrow, next Friday, 25 December, 2026-12-25*
- Times: *4 PM, 10:30 am, 16:00*
- Phones: *8882361740, +91 88823 61740*
- Services: haircut, facial, massage, dental checkup, consultation (with prices)

**Confirmation flow:** when all 5 slots are filled, the agent reads the
summary back and waits for "yes". Only then is anything saved. It also
checks the slot isn't already taken. This is deliberate: **a booking system
must never guess** — wrong bookings are worse than slow bookings.

**Cancel flow:** asks for the mobile number, cancels that number's latest
confirmed appointment.

### 3.4 Session memory
Each `session_id` gets a `Session` object stored in a dictionary: filled
slots, what question we just asked (`awaiting`), whether we're waiting for
confirmation, and message history. This is what makes it a *conversation*
instead of one-shot Q&A. (In production you'd store sessions in Redis so
multiple server copies can share them.)

### 3.5 SQLite storage — `app/db.py`
One table, `appointments`: id, name, service, date, time, phone, status,
created_at. SQLite is built into Python — no database server to install,
perfect for a demo. Functions: `create_appointment`, `list_appointments`,
`cancel_appointment`, `slot_taken`.

### 3.6 Optional LLM (the "AI" upgrade path)
If `OPENAI_API_KEY` or `GROQ_API_KEY` is set, the final reply is sent to the
LLM with one instruction: *"Rephrase warmly for voice; keep every fact
exactly the same."* The LLM **only polishes wording** — it never decides
bookings. If the API fails, the original reply is used. No key = full demo
mode, zero cost.

**Interview gold:** this shows you understand *where* LLMs belong (language)
and where they don't (business rules / database writes).

---

## 4. Data flow: one voice booking, step by step

1. User taps 🎤 and says: **"Book a haircut tomorrow at 4 PM."**
2. `SpeechRecognition` → text. `app.js` sends
   `POST /chat {session_id: "web-x1", message: "Book a haircut tomorrow at 4 PM"}`.
3. `agent.py`: intent = `book`. Extractors fill service=Haircut,
   date=tomorrow, time=16:00. Missing: name, phone.
4. Reply: *"Sure! May I know your name?"* + booking_state. UI shows bubble,
   updates summary card, speaks the question.
5. User: **"My name is Pawan Sharma."** → name filled. Reply asks for phone.
6. User: **"8882361740."** → all slots filled. Reply: *"Please confirm:
   Haircut for Pawan Sharma on 2026-12-19 at 16:00, phone 8882361740.
   Say yes to confirm."*
7. User: **"Yes."** → slot-conflict check → saved to SQLite → reply with
   booking ID. UI refreshes the appointments list. 🎉

Total: 4 short voice turns, one confirmed appointment.

---

## 5. Tech choices and why

| Choice | Why |
|---|---|
| FastAPI | Modern, fast, auto API docs, asked in AI job posts |
| Rule-based agent first | Works offline, free, predictable — demos never fail |
| LLM optional, polish-only | Shows AI skill without hallucination risk or cost |
| SQLite | Zero setup; swap for PostgreSQL later without changing logic |
| Web Speech API | Free voice in/out; no Twilio/Whisper cost for the demo |
| Vanilla JS frontend | No build step; easy to explain line by line |
| pytest tests | Proves the logic works; interviewers love tests |

---

## 6. Folder structure explained

```
voice-ai-appointment-agent/
├── app/
│   ├── __init__.py     # makes app/ a Python package
│   ├── main.py         # FastAPI routes + serves the frontend
│   ├── agent.py        # 🧠 intent, slot filling, memory, LLM polish
│   └── db.py           # SQLite: create/list/cancel appointments
├── frontend/
│   ├── index.html      # page structure
│   ├── style.css       # light design, gold/walnut accents
│   └── app.js          # mic, speech, chat, booking card
├── tests/
│   └── test_agent.py   # 15 tests: intents, extractors, full flows
├── README.md           # GitHub showcase page
├── BLUEPRINT.md        # 👈 this file
├── requirements.txt    # pip dependencies
├── .env.example        # optional API keys template
└── .gitignore          # keeps .venv/.env/db out of Git
```

---

## 7. How to extend it

### 📞 Real phone calls (Twilio)
1. Create a Twilio account, buy a number.
2. Point the number's voice webhook to your deployed `/chat`-style endpoint.
3. Twilio sends speech-to-text results; you reply with TwiML `<Say>` or
   generated audio. The agent brain (`agent.py`) stays exactly the same —
   only the "ears and mouth" change. That's the beauty of separating the
   brain from the voice layer.

### 💬 WhatsApp booking + reminders
- Connect Twilio WhatsApp or Meta WhatsApp API to the same `/chat` endpoint
  (use the phone number as `session_id`).
- Or use **n8n**: webhook → HTTP request to `/chat` → WhatsApp reply node.
  Add a scheduled n8n workflow that reads `/appointments` and sends
  reminders 1 hour before. (This connects nicely with your existing
  WhatsApp Appointment Reminder project.)

### 📅 Google Calendar
- On confirmation, create a Calendar event via Google Calendar API.
- Before confirming, check free/busy so double-booking is impossible
  across phone, web, and walk-ins.

### 🤖 Real LLM brain
- Replace/augment `detect_intent` with an LLM call that returns structured
  JSON: `{intent, name, service, date, time, phone}`.
- Keep the confirmation + database logic deterministic. Use function
  calling / structured outputs so the LLM output is always parseable.
- Add Hindi/Hinglish: LLM handles mixed language far better than regex.

### 🚀 Deploy it
- Render/Railway free tier: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- Move SQLite → PostgreSQL, sessions → Redis, restrict CORS to your domain.

---

## 8. Interview Q&A prep (honest, fresher-level)

**Q: What does your project do?**
A: "It's a voice AI agent that books appointments. The user speaks in the
browser, speech becomes text, my FastAPI backend detects the intent and
collects booking details across turns, saves to SQLite after confirmation,
and the reply is spoken back."

**Q: Where is the AI in it? Isn't it just rules?**
A: "The demo mode is rule-based so it works offline and free — intent
detection and slot filling. If an OpenAI or Groq key is set, an LLM
polishes replies. I kept booking logic deterministic on purpose, because a
booking system shouldn't hallucinate a slot. The next step is LLM-based
intent extraction with structured JSON."

**Q: How does conversation memory work?**
A: "Each user gets a session_id. The backend stores filled slots and what
question was asked, per session, so the agent only asks for what's missing.
In production I'd move sessions to Redis."

**Q: How does voice work without paid APIs?**
A: "Browser Web Speech API — SpeechRecognition for speech-to-text and
speechSynthesis for text-to-speech. Free in Chrome/Edge. For phone calls
I'd swap in Twilio; the agent brain wouldn't change."

**Q: How do you prevent wrong/double bookings?**
A: "Three checks: all 5 slots must be filled, the user must explicitly
confirm, and I check the database that the date+time slot is free before
saving."

**Q: How did you test it?**
A: "15 pytest tests — intent detection, date/time/phone extraction, a full
multi-turn booking conversation, and the cancel flow. They run against a
temporary database."

**Q: What would you build next?**
A: "Twilio phone integration, WhatsApp reminders via n8n, Google Calendar
sync, and Hindi voice support."

**Q: What was the hardest part?**
A: "Parsing natural dates and times — 'tomorrow', 'next Friday', '4 PM' —
and making slot filling feel natural when users give three details in one
sentence or one detail at a time."

---

## 9. Your 30-second pitch

> "I built a Voice AI Appointment Agent with Python and FastAPI. You speak
> to it in the browser, it understands whether you want to book, cancel, or
> ask prices, collects your name, service, date, time, and phone across the
> conversation, confirms with you, and saves the booking — then speaks the
> confirmation back. It works fully offline in demo mode, and with an LLM
> API key the replies get AI-polished. It's tested with pytest and ready to
> extend to Twilio phone calls and WhatsApp reminders."

---

*Built for Vayu (Pawan Sharma) as a showcase project — GitHub, LinkedIn,
Upwork, and interviews. Demo data only; no real clients or metrics claimed.*
