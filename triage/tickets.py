"""Read only ticket snapshot lookup and time handling."""
from dataclasses import dataclass
from datetime import date, datetime, time

from .ingest import Ticket


@dataclass(frozen=True)
class LookupResult:
    state: str
    ticket: Ticket | None


def lookup(ticket_id: str | None, tickets: dict[str, Ticket], malformed: bool = False) -> LookupResult:
    if malformed:
        return LookupResult("malformed", None)
    if ticket_id is None:
        return LookupResult("no_id", None)
    ticket = tickets.get(ticket_id)
    return LookupResult("found" if ticket else "not_found", ticket)


def slot_passed(ticket: Ticket, at: datetime) -> bool:
    if not ticket.visit_date or not ticket.slot:
        return False
    end = time.fromisoformat(ticket.slot.split("-")[1])
    end_at = datetime.combine(date.fromisoformat(ticket.visit_date), end, tzinfo=at.tzinfo)
    return at >= end_at
