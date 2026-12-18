"""Tests for intent detection, slot filling, and the full booking flow."""
import os
import sys
import tempfile
from pathlib import Path

# Use a throwaway database for tests (must be set before importing app.db)
os.environ["APPOINTMENTS_DB"] = str(Path(tempfile.mkdtemp()) / "test_appointments.db")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import agent  # noqa: E402


def fresh(session="t"):
    agent.reset_session(session)
    return session


# --------------------------------------------------------------- intents
def test_greeting_intent():
    assert agent.detect_intent("Hello there") == "greeting"


def test_book_intent():
    assert agent.detect_intent("I want to book an appointment") == "book"


def test_cancel_intent():
    assert agent.detect_intent("Please cancel my appointment") == "cancel"


def test_pricing_intent():
    assert agent.detect_intent("How much does a facial cost?") == "pricing"


def test_hours_intent():
    assert agent.detect_intent("What are your opening hours?") == "hours"


def test_fallback_intent():
    assert agent.detect_intent("Tell me a joke about the moon") == "fallback"


# ------------------------------------------------------------ extractors
def test_extract_service():
    assert agent.extract_service("I need a haircut") == "Haircut"
    assert agent.extract_service("dental checkup please") == "Dental Checkup"
    assert agent.extract_service("something else") is None


def test_extract_phone():
    assert agent.extract_phone("my number is 8882361740") == "8882361740"
    assert agent.extract_phone("+91 88823 61740") == "8882361740"
    assert agent.extract_phone("12345") is None


def test_extract_time():
    assert agent.extract_time("at 4 PM") == "16:00"
    assert agent.extract_time("10:30 am") == "10:30"
    assert agent.extract_time("16:00") == "16:00"


def test_extract_date_tomorrow():
    from datetime import date, timedelta
    assert agent.extract_date("tomorrow") == (date.today() + timedelta(days=1)).isoformat()


# --------------------------------------------------------- booking flows
def test_full_booking_conversation():
    s = fresh("book1")
    r = agent.handle_message(s, "Hi, I want to book a haircut tomorrow at 4 PM")
    assert r["intent"] == "book"
    assert r["booking_state"]["slots"]["service"] == "Haircut"
    assert r["booking_state"]["slots"]["time"] == "16:00"

    r = agent.handle_message(s, "My name is Pawan Sharma")
    assert r["booking_state"]["slots"]["name"] == "Pawan Sharma"

    r = agent.handle_message(s, "8882361740")
    assert r["booking_state"]["awaiting_confirmation"] is True
    assert "confirm" in r["reply"].lower()

    r = agent.handle_message(s, "yes")
    assert r["appointment"] is not None
    assert r["appointment"]["service"] == "Haircut"
    assert r["appointment"]["status"] == "confirmed"


def test_booking_asks_missing_slots_one_by_one():
    s = fresh("book2")
    r = agent.handle_message(s, "Book an appointment")
    assert "name" in r["reply"].lower()
    r = agent.handle_message(s, "Asha")
    assert "service" in r["reply"].lower()


def test_cancel_flow():
    s = fresh("cancel1")
    agent.handle_message(s, "Book a facial tomorrow at 11 AM")
    agent.handle_message(s, "My name is Asha")
    agent.handle_message(s, "9999999999")
    booked = agent.handle_message(s, "yes")
    assert booked["appointment"] is not None

    s2 = fresh("cancel2")
    r = agent.handle_message(s2, "Cancel my appointment")
    assert r["intent"] == "cancel"
    r = agent.handle_message(s2, "9999999999")
    assert "cancelled" in r["reply"].lower()


def test_pricing_and_hours_replies():
    s = fresh("info1")
    assert "₹" in agent.handle_message(s, "How much is a massage?")["reply"]
    assert "10 AM" in agent.handle_message(s, "When do you open?")["reply"]


def test_fallback_reply():
    s = fresh("fb1")
    r = agent.handle_message(s, "asdf qwerty")
    assert r["intent"] == "fallback"
