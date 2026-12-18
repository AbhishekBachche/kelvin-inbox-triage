"""Run the support inbox triage pipeline."""
import argparse

from triage.drafter import draft
from triage.ingest import load_input
from triage.policy import Context, decide
from triage.report import write_outputs
from triage.threads import group_messages
from triage.tickets import lookup


def triage(path: str) -> list[dict]:
    data = load_input(path)
    rows = []
    for thread in group_messages(data.messages):
        entities = thread.entities
        result = lookup(entities.ticket_id, data.tickets, entities.malformed)
        outcome, reasons = decide(Context(thread, result))
        for message in thread.messages:
            actionable = message.id == thread.latest.id
            row_reasons = list(reasons)
            if not actionable:
                row_reasons.append("Earlier message; use the latest thread decision")
            rows.append({
                "id": message.id,
                "thread": thread.id,
                "category": outcome.category,
                "route": outcome.route,
                "team": outcome.team,
                "priority": outcome.priority,
                "ticket_id": result.ticket.id if result.ticket else None,
                "ticket_lookup": result.state,
                "ticket_status": result.ticket.status if result.ticket else None,
                "pii_redacted": message.pii_redacted,
                "language": entities.language,
                "draft": draft(outcome, result.ticket, entities.language) if actionable else None,
                "reasons": "; ".join(row_reasons),
            })
    return sorted(rows, key=lambda row: row["id"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", default="data/client-inbox.json")
    args = parser.parse_args()
    rows = triage(args.path)
    write_outputs(rows)
    print(f"Processed {len(rows)} emails.")
    print("Wrote out/triage.csv and out/report.md")


if __name__ == "__main__":
    main()
