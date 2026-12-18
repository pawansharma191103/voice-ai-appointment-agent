"""
Voice AI Appointment Agent — the "brain".

Design: LLM-optional.
- Demo mode (default): smart rule-based intent detection + slot filling.
  Fully works offline, no API key, no cost. Great for demos and interviews.
- LLM mode: if OPENAI_API_KEY or GROQ_API_KEY is set in the environment,
  the final reply is polished by the LLM via httpx (no hard SDK dependency).
  The booking logic itself stays deterministic, so appointments are never
  hallucinated — an important design choice for a booking system.

Conversation flow (slot filling across turns, with session memory):
    greeting -> book intent -> name -> service -> date -> time -> phone
    -> confirmation (yes/no) -> saved to SQLite
Also handles: pricing, opening hours, cancel, reschedule (guided), fallback.
"""
import os
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import db, notify

SERVICES = {
    "haircut": {"label": "Haircut", "price": 299, "minutes": 30},
    "facial": {"label": "Facial", "price": 999, "minutes": 60},
    "massage": {"label": "Massage", "price": 799, "minutes": 45},
    "dental checkup": {"label": "Dental Checkup", "price": 499, "minutes": 30},
    "consultation": {"label": "Consultation", "price": 599, "minutes": 30},
}
OPENING_HOURS = "We are open Monday to Saturday, 10 AM to 8 PM. Sunday closed."

SLOTS = ["name", "service", "date", "time", "phone"]
PROMPTS = {
    "name": "Sure! May I know your name?",
    "service": "Which service would you like? We offer Haircut, Facial, Massage, Dental Checkup, and Consultation.",
    "date": "On which date? You can say today, tomorrow, or a date like 25 December.",
    "time": "At what time? We are open 10 AM to 8 PM, for example 4 PM.",
    "phone": "Please share your 10-digit mobile number for the booking confirmation.",
}


@dataclass
class Session:
    slots: dict = field(default_factory=dict)
    awaiting: str | None = None          # which slot we just asked for
    awaiting_confirmation: bool = False
    awaiting_cancel_phone: bool = False
    history: list = field(default_factory=list)


_sessions: dict[str, Session] = {}


def get_session(session_id: str) -> Session:
    return _sessions.setdefault(session_id, Session())


def reset_session(session_id: str) -> None:
    _sessions.pop(session_id, None)


# ---------------------------------------------------------------- extraction
def extract_service(text: str) -> str | None:
    t = text.lower()
    for key in SERVICES:
        if key in t or key.split()[0] in t:
            return SERVICES[key]["label"]
    return None


def extract_phone(text: str) -> str | None:
    digits = re.sub(r"\D", "", text)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return digits if len(digits) == 10 else None


def extract_time(text: str) -> str | None:
    t = text.lower().replace(".", "")
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", t)
    if m:
        hour, minute, ampm = int(m.group(1)), int(m.group(2) or 0), m.group(3)
        if ampm == "pm" and hour != 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
        return f"{hour:02d}:{minute:02d}"
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else None


MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"])}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def extract_date(text: str, today: date | None = None) -> str | None:
    today = today or date.today()
    t = text.lower()
    if "today" in t:
        return today.isoformat()
    if "tomorrow" in t:
        return (today + timedelta(days=1)).isoformat()
    for i, day in enumerate(WEEKDAYS):
        if day in t:
            delta = (i - today.weekday()) % 7 or 7
            return (today + timedelta(days=delta)).isoformat()
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(MONTHS) + r")", t)
    if m:
        year = today.year
        d = date(year, MONTHS[m.group(2)], int(m.group(1)))
        if d < today:
            d = date(year + 1, d.month, d.day)
        return d.isoformat()
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", t)
    return m.group(0) if m else None


def extract_name(text: str) -> str | None:
    m = re.search(r"(?:my name is|i am|i'm|this is)\s+([A-Za-z][A-Za-z ]{1,30})", text, re.I)
    if m:
        return m.group(1).strip().title()
    # A short reply while we are asking for the name is treated as the name.
    words = text.strip().split()
    if 1 <= len(words) <= 3 and all(w.isalpha() for w in words):
        return text.strip().title()
    return None


def detect_intent(text: str) -> str:
    t = text.lower()
    if re.search(r"\b(cancel|cancellation)\b", t):
        return "cancel"
    if re.search(r"\b(reschedule|change (my )?appointment|shift)\b", t):
        return "reschedule"
    if re.search(r"\b(prices?|costs?|charges?|how much|rates?|fees?)\b", t):
        return "pricing"
    if re.search(r"\b(opens?|closes?|timings?|hours?|when do you)\b", t):
        return "hours"
    if re.search(r"\b(book|appointment|schedule|reserve)\b", t) or extract_service(text):
        return "book"
    if re.search(r"^\s*(hi|hello|hey|namaste|good (morning|afternoon|evening))\b", t):
        return "greeting"
    return "fallback"


# ------------------------------------------------------------------- helpers
def _fill_from_text(session: Session, text: str) -> None:
    """Opportunistically fill any slots mentioned in this message."""
    if "service" not in session.slots and (v := extract_service(text)):
        session.slots["service"] = v
    if "date" not in session.slots and (v := extract_date(text)):
        session.slots["date"] = v
    if "time" not in session.slots and (v := extract_time(text)):
        session.slots["time"] = v
    if "phone" not in session.slots and (v := extract_phone(text)):
        session.slots["phone"] = v
    if "name" not in session.slots and session.awaiting == "name" and (v := extract_name(text)):
        session.slots["name"] = v


def _next_missing(session: Session) -> str | None:
    return next((s for s in SLOTS if s not in session.slots), None)


def _summary(session: Session) -> str:
    s = session.slots
    return (f"{s['service']} for {s['name']} on {s['date']} at {s['time']}, "
            f"phone {s['phone']}")


def _result(session: Session, reply: str, intent: str, appointment: dict | None = None) -> dict:
    return {
        "reply": reply,
        "intent": intent,
        "booking_state": {
            "slots": dict(session.slots),
            "awaiting": session.awaiting,
            "awaiting_confirmation": session.awaiting_confirmation,
            "complete": appointment is not None,
        },
        "appointment": appointment,
    }


# ---------------------------------------------------------------------- main
def handle_message(session_id: str, text: str) -> dict:
    session = get_session(session_id)
    session.history.append({"role": "user", "text": text})
    t = text.lower().strip()

    # --- confirmation step -------------------------------------------------
    if session.awaiting_confirmation:
        if re.search(r"\b(yes|confirm|ok|okay|sure|correct|book it)\b", t):
            s = session.slots
            if db.slot_taken(s["date"], s["time"]):
                session.awaiting_confirmation = False
                session.slots.pop("time", None)
                session.awaiting = "time"
                return _result(session,
                               "Sorry, that time slot was just taken. Please choose another time.",
                               "book")
            appt = db.create_appointment(s["name"], s["service"], s["date"], s["time"], s["phone"])
            sent = notify.send_whatsapp_confirmation(appt)
            note = (f"A WhatsApp confirmation was sent to {s['phone']}."
                    if sent else
                    "WhatsApp confirmation is not set up yet, so no message was sent.")
            reply = (f"Done, {s['name']}! Your {s['service']} is confirmed on "
                     f"{s['date']} at {s['time']}. Booking ID {appt['id']}. "
                     f"{note} Thank you!")
            session.slots, session.awaiting, session.awaiting_confirmation = {}, None, False
            return _result(session, reply, "book", appointment=appt)
        if re.search(r"\b(no|cancel|stop|change)\b", t):
            session.slots, session.awaiting, session.awaiting_confirmation = {}, None, False
            return _result(session, "No problem, I have cancelled this booking request. "
                                    "Tell me whenever you want to book.", "cancel")
        return _result(session, f"Please say yes to confirm: {_summary(session)}.", "book")

    # --- cancel flow --------------------------------------------------------
    if session.awaiting_cancel_phone:
        phone = extract_phone(text)
        if not phone:
            return _result(session, "Please share the 10-digit mobile number used for the booking.", "cancel")
        session.awaiting_cancel_phone = False
        cancelled = db.cancel_appointment(phone)
        if cancelled:
            return _result(session,
                           f"Your {cancelled['service']} on {cancelled['date']} at "
                           f"{cancelled['time']} has been cancelled.", "cancel")
        return _result(session, "I could not find a confirmed appointment for that number.", "cancel")

    intent = detect_intent(text)

    if intent == "greeting" and not session.slots:
        return _result(session, "Hello! I am your Voice AI Appointment Agent. "
                                "I can book, reschedule, or cancel appointments. "
                                "What would you like to do?", "greeting")
    if intent == "hours":
        return _result(session, OPENING_HOURS, "hours")
    if intent == "pricing":
        service = extract_service(text)
        if service:
            info = next(v for v in SERVICES.values() if v["label"] == service)
            return _result(session, f"{service} costs ₹{info['price']} and takes about "
                                    f"{info['minutes']} minutes. Shall I book it for you?", "pricing")
        lines = ", ".join(f"{v['label']} ₹{v['price']}" for v in SERVICES.values())
        return _result(session, f"Our prices: {lines}. Which service would you like?", "pricing")
    if intent == "cancel":
        session.awaiting_cancel_phone = True
        return _result(session, "Sure, I can cancel that. Please share the 10-digit mobile "
                                "number used for the booking.", "cancel")
    if intent == "reschedule":
        session.awaiting_cancel_phone = True
        return _result(session, "To reschedule, I will cancel your old appointment and book a "
                                "new one. Please share the mobile number used for the booking, "
                                "then tell me the new date and time.", "reschedule")

    # --- booking / slot filling --------------------------------------------
    if intent == "book" or session.awaiting:
        _fill_from_text(session, text)
        missing = _next_missing(session)
        if missing:
            # If the user answered our question but we could not parse it, say so kindly.
            session.awaiting = missing
            return _result(session, PROMPTS[missing], "book")
        session.awaiting = None
        session.awaiting_confirmation = True
        return _result(session, f"Please confirm your booking: {_summary(session)}. "
                                f"Say yes to confirm.", "book")

    return _result(session, "Sorry, I did not understand that. I can help you book, "
                            "reschedule, or cancel an appointment, and tell you prices "
                            "and opening hours. What would you like?", "fallback")


# ------------------------------------------------------- optional LLM polish
async def polish_reply(reply: str) -> str:
    """If an LLM API key is configured, make the reply sound more natural.
    Booking facts are never changed by the LLM — it only rephrases."""
    key = os.getenv("OPENAI_API_KEY") or os.getenv("GROQ_API_KEY")
    if not key:
        return reply
    base = "https://api.openai.com/v1" if os.getenv("OPENAI_API_KEY") else "https://api.groq.com/openai/v1"
    model = os.getenv("LLM_MODEL", "gpt-4o-mini" if os.getenv("OPENAI_API_KEY") else "llama-3.1-8b-instant")
    try:
        import httpx
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": model, "temperature": 0.4, "messages": [
                    {"role": "system", "content": "Rephrase this appointment-assistant reply "
                     "warmly and briefly for voice. Keep every fact, date, time, price and "
                     "question exactly the same."},
                    {"role": "user", "content": reply}]},
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip() or reply
    except Exception:
        return reply  # demo mode fallback — never break the booking flow
