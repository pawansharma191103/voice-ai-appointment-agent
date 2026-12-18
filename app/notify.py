"""Optional WhatsApp confirmation via Twilio.

The project works fully without this. To enable real WhatsApp messages:
1. Create a free Twilio account and open the WhatsApp Sandbox
   (Twilio Console -> Messaging -> Try it out -> Send a WhatsApp message).
2. From your phone, send the sandbox join code (e.g. "join <two-words>")
   to the sandbox number (+1 415 523 8886) on WhatsApp. This opts your
   number in — Twilio will not message numbers that have not joined.
3. Set these environment variables before starting the server:
       TWILIO_ACCOUNT_SID=ACxxxx
       TWILIO_AUTH_TOKEN=xxxx
       TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
4. Book an appointment — a WhatsApp confirmation is sent to the
   10-digit Indian mobile number entered during booking.

Never commit real credentials to GitHub; keep them in your environment.
"""
import os


def whatsapp_configured() -> bool:
    return bool(os.getenv("TWILIO_ACCOUNT_SID")
                and os.getenv("TWILIO_AUTH_TOKEN")
                and os.getenv("TWILIO_WHATSAPP_FROM"))


def confirmation_text(appt: dict) -> str:
    return (f"Hello {appt['name']}! Your {appt['service']} appointment is "
            f"confirmed on {appt['date']} at {appt['time']}. "
            f"Booking ID {appt['id']}. Thank you!")


def send_whatsapp_confirmation(appt: dict) -> bool:
    """Send a WhatsApp confirmation. Returns True only if Twilio accepted it.

    Returns False (and never raises) when Twilio is not configured or the
    send fails, so a messaging problem can never break a booking.
    """
    if not whatsapp_configured():
        return False
    try:
        import httpx
        sid = os.environ["TWILIO_ACCOUNT_SID"]
        phone = appt["phone"].lstrip("+")
        if len(phone) == 10:  # Indian mobile without country code
            phone = "91" + phone
        r = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            auth=(sid, os.environ["TWILIO_AUTH_TOKEN"]),
            data={
                "From": os.environ["TWILIO_WHATSAPP_FROM"],
                "To": f"whatsapp:+{phone}",
                "Body": confirmation_text(appt),
            },
            timeout=10,
        )
        return r.status_code in (200, 201)
    except Exception:
        return False
