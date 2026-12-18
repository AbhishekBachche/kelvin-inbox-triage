"""Ordered routing rules. The first matching rule decides the thread."""
import re
from dataclasses import dataclass
from typing import Callable

from .threads import Thread
from .tickets import LookupResult, slot_passed


@dataclass(frozen=True)
class Context:
    thread: Thread
    lookup: LookupResult

    @property
    def text(self) -> str:
        return self.thread.latest.text.lower()


@dataclass(frozen=True)
class Outcome:
    category: str
    route: str
    team: str | None
    priority: str
    reason: str


def contains(pattern: str) -> Callable[[Context], bool]:
    compiled = re.compile(pattern, re.I)
    return lambda ctx: bool(compiled.search(ctx.text))


def missed_or_chased(ctx: Context) -> bool:
    ticket = ctx.lookup.ticket
    if not ticket or ticket.status != "scheduled":
        return False
    at = ctx.thread.latest.received
    if slot_passed(ticket, at):
        return True
    return len(ctx.thread.messages) >= 3 and ticket.visit_date == at.date().isoformat()


def answerable(ctx: Context) -> bool:
    ticket = ctx.lookup.ticket
    if not ticket or not re.search(r"\b(status|update|scheduled|schedule|date|visit|confirmed|when|kab|hoga|aayega|technician|service)\b", ctx.text):
        return False
    if ticket.status == "awaiting_part":
        return True
    return (ticket.status == "scheduled" and bool(ticket.visit_date and ticket.slot)
            and not slot_passed(ticket, ctx.thread.latest.received))


def vendor(ctx: Context) -> bool:
    return bool(re.search(r"\binvoice\b.*\b(overdue|payment)\b",
                          ctx.text, re.S))


# Each entry is (name, predicate, outcome). The final rule handles all remaining input.
RULES: list[tuple[str, Callable[[Context], bool], Outcome]] = [
    ("non_customer", vendor, Outcome("non_customer", "no_reply", "accounts", "P3", "Supplier invoice; forward to accounts")),
    ("sales", contains(r"\bpartnership\b[\s\S]*\b(platform|brands|demo)\b"), Outcome("non_customer", "no_reply", None, "P3", "Sales pitch; archive without reply")),
    ("safety", contains(r"\b(burning|smoke|shock|fire|spark)\b"), Outcome("safety", "escalate", "supervisor", "P1", "Potential safety issue")),
    ("misconduct", contains(r"\b(rude|bribe|misbehave)\b|extra (cash|money)|cash.*(parts|technician)"), Outcome("misconduct", "escalate", "supervisor", "P1", "Staff misconduct reported")),
    ("legal", contains(r"consumer forum|\b(court|lawyer)\b|third visit"), Outcome("legal", "escalate", "supervisor", "P1", "Legal threat or repeated failure")),
    ("missed_or_chased", missed_or_chased, Outcome("service_delay", "escalate", "dispatch", "P1", "Slot ended or repeated chasers for today's slot")),
    ("refund", contains(r"\brefund\b|money back|\bkh[ -]\d+"), Outcome("refund", "route_to_team", "returns", "P2", "Refund requires returns team")),
    ("action", contains(r"\b(cancel|reschedule)\b"), Outcome("service_action", "route_to_team", "dispatch", "P2", "Ticket action requires dispatch")),
    ("warranty", contains(r"\b(warranty|aadhaar|attached|attaching)\b"), Outcome("warranty", "route_to_team", "warranty", "P2", "Documents require warranty review")),
    ("ambiguous", lambda c: c.thread.entities.ambiguous, Outcome("ambiguous_id", "route_to_team", "triage", "P2", "Multiple service IDs require review")),
    ("malformed", lambda c: c.lookup.state == "malformed", Outcome("malformed_id", "draft_for_approval", None, "P2", "Ask for the correct service ID")),
    ("missing", lambda c: c.lookup.state == "not_found", Outcome("service_status", "route_to_team", "dispatch", "P2", "Service ID absent from export")),
    ("unassigned", lambda c: bool(c.lookup.ticket and c.lookup.ticket.status == "unassigned"), Outcome("service_status", "route_to_team", "dispatch", "P2", "Ticket needs assignment")),
    ("answerable", answerable, Outcome("service_status", "draft_for_approval", None, "P2", "Ticket snapshot supports a status draft")),
    ("fallback", lambda c: True, Outcome("unknown", "route_to_team", "triage", "P2", "No supported rule matched")),
]


def decide(ctx: Context) -> tuple[Outcome, list[str]]:
    for name, predicate, outcome in RULES:
        if predicate(ctx):
            reasons = [outcome.reason]
            if len(ctx.thread.messages) > 1:
                reasons.append(f"{len(ctx.thread.messages)} messages on this ticket")
            return outcome, reasons
    raise AssertionError("Missing fallback rule")
