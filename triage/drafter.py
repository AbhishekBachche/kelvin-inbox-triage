"""Render approved facts using fixed templates."""
from datetime import date, time

from .ingest import Ticket
from .policy import Outcome


def clock_text(value: str) -> str:
    t = time.fromisoformat(value)
    hour = t.hour % 12 or 12
    minutes = f":{t.minute:02}" if t.minute else ""
    return f"{hour}{minutes} {'am' if t.hour < 12 else 'pm'}"


def slot_text(ticket: Ticket) -> str:
    day = date.fromisoformat(ticket.visit_date)
    weekdays = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    start, end = ticket.slot.split("-")
    first, last = clock_text(start), clock_text(end)
    if first[-2:] == last[-2:]:
        first = first[:-3]
    return f"{weekdays[day.weekday()]} {day.day} {months[day.month - 1]}, {first}-{last}"


def draft(outcome: Outcome, ticket: Ticket | None, language: str) -> str | None:
    if outcome.route != "draft_for_approval":
        return None
    hinglish = language == "hinglish"
    if outcome.category == "malformed_id":
        body = ("Please apna sahi service request number bhej dijiye, taaki hum status check kar saken."
                if hinglish else "Please share your correct service request number so we can check its status.")
    elif ticket and ticket.status == "scheduled":
        when = slot_text(ticket)
        body = (f"Aapki service request {ticket.id} ka visit {when} ke liye scheduled hai."
                if hinglish else f"Your service visit for {ticket.id} is scheduled for {when}.")
    elif ticket and ticket.status == "awaiting_part":
        body = (f"Aapki service request {ticket.id} ke liye part ka intezar hai. Abhi visit ki date confirm nahi hai."
                if hinglish else f"Your service request {ticket.id} is awaiting a part. A visit date is not yet confirmed.")
    else:
        raise ValueError("No template for draft outcome")
    return f"{body}\n\nKelvin Home Appliances Support"
