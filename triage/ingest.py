"""Read input and immediately redact message text."""
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .redact import redact


@dataclass(frozen=True)
class Message:
    id: str
    received: datetime
    text: str
    pii_redacted: bool


@dataclass(frozen=True)
class Ticket:
    id: str
    product: str
    status: str
    visit_date: str | None
    slot: str | None


@dataclass(frozen=True)
class InboxData:
    messages: list[Message]
    tickets: dict[str, Ticket]


def load_input(path: str) -> InboxData:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    messages = []
    for item in raw["inbox"]:
        if not re.fullmatch(r"m\d{2,}", item["id"]):
            raise ValueError("Invalid message ID")
        clean = redact(item["subject"] + "\n" + item["body"])
        received = datetime.fromisoformat(item["received"])
        if received.utcoffset() is None:
            raise ValueError("Message timestamps must include a timezone")
        messages.append(Message(item["id"], received, clean.text, clean.found))
    tickets = {}
    for item in raw["open_tickets_export"]["tickets"]:
        ticket = Ticket(item["ticket"], item["product"], item["status"],
                        item.get("visit_date"), item.get("slot"))
        if not re.fullmatch(r"SR-\d{5}", ticket.id) or not re.fullmatch(r"[a-z_]+", ticket.status):
            raise ValueError("Invalid ticket ID or status")
        if ticket.id in tickets:
            raise ValueError("Duplicate ticket ID in export")
        tickets[ticket.id] = ticket
    if len({m.id for m in messages}) != len(messages):
        raise ValueError("Duplicate message ID")
    return InboxData(messages, tickets)
