# Kelvin support inbox triage

Requires Python 3.10 or newer. All runtime and test code uses the standard library.

## Run

```bash
python run.py
python -m unittest -v
```

To use another input file, run `python run.py path/to/inbox.json`. The input must have the same structure as `data/client-inbox.json`.

The command writes `out/triage.csv` and `out/report.md`. Each email gets a row. Messages with the same service ID share a decision based on the latest received message. Only that message carries the draft, so a reviewer can send one reply per thread.

## How it works

The pipeline redacts message text before extracting IDs or applying the ordered rules in `triage/policy.py`. Ticket facts come from the supplied export. Templates produce English and Hinglish drafts for human approval. The program does not send messages or change tickets.

Slot checks use the latest message's timezone and received time. A slot ends at the stated end time. Three or more messages about a ticket with a slot that day also trigger escalation. In the sample, the 12:22 message precedes the 13:00 slot end, so repeated chasers cause the escalation.

The tests compare routes, teams and resolved ticket IDs with `tests/golden.json`. They also cover redaction, slot boundaries, missing and malformed IDs, language, and duplicate drafts.

## Limits

The export is a snapshot and may be stale. A reviewer should check live ticket data before sending a draft. Keyword rules can miss unfamiliar wording, and grouping by service ID assumes the ID identifies the same customer conversation. Production use needs live ticket access, stronger identity and thread handling, broader privacy coverage, and monitoring.
