"""Write review files containing only derived routing data and templates."""
import csv
from pathlib import Path

FIELDS = ("id", "thread", "category", "route", "team", "priority", "ticket_id",
          "ticket_lookup", "ticket_status", "pii_redacted", "language", "draft", "reasons")


def write_outputs(rows: list[dict], out_dir: str = "out") -> None:
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "triage.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    routes = ("escalate", "draft_for_approval", "route_to_team", "no_reply")
    lines = ["# Support review queue", "", f"Emails: {len(rows)}", ""]
    for route in routes:
        lines.append(f"- {route}: {sum(r['route'] == route for r in rows)}")
    lines.append("")
    sections = (
        ("P1 escalations", [r for r in rows if r["route"] == "escalate" and r["priority"] == "P1"]),
        ("Other escalations", [r for r in rows if r["route"] == "escalate" and r["priority"] != "P1"]),
        ("Drafts for approval", [r for r in rows if r["route"] == "draft_for_approval"]),
        ("Team queues", [r for r in rows if r["route"] == "route_to_team"]),
        ("No reply", [r for r in rows if r["route"] == "no_reply"]),
    )
    for title, items in sections:
        lines.extend([f"## {title}", ""])
        for row in items:
            lines.append(f"- {row['id']} | {row['thread']} | {row['team'] or '—'} | {row['priority']} | {row['reasons']}")
            if row["draft"]:
                lines.extend(["", *[f"  {line}" if line else "" for line in row["draft"].splitlines()], ""])
        if not items:
            lines.append("None.")
        lines.append("")
    (folder / "report.md").write_text("\n".join(lines), encoding="utf-8")
