# Codex prompts (used in order, kept for the reviewers)

## Prompt 1: ask for a plan, no code yet

```
You are working in this repo. Read, in this order:
  1. data/client-inbox.json   (client brief, 24 emails, ticket export)
  2. docs/ARCHITECTURE.md      (my design)
  3. tests/golden.json         (hand-labelled expected route for every email)

Do NOT write code yet. Propose an implementation plan:
- module list and the function signatures for each
- the exact order of the policy rules
- how you will handle: loose ticket IDs ("sr 40133"), malformed IDs ("SR-4011"),
  tickets missing from the export, slots that have already passed, repeat emails
  on the same ticket, Hinglish, and PII redaction
- which tests you will write
Point out anything in my design you think is wrong or over-built.
```

## Push back on the plan if it does any of these

- [ ] Uses an LLM to write dates/status → **No. Facts come from ticket data via templates (D2).**
- [ ] Adds dependencies (LangChain, pandas, vector DB) → **Standard library only. `python run.py` must just work (D8).**
- [ ] Redacts PII after classification or only in the output → **Redact first, before anything else (D4).**
- [ ] Defaults unknown emails to "draft" → **Fail closed. Unknown goes to `route_to_team: triage` (D3).**
- [ ] Treats each email on its own → **Group by ticket. The latest message decides (D6).**
- [ ] Uses `datetime.now()` for slot checks → **Use the email's `received` time, so runs are reproducible.**
- [ ] Changes golden.json to make tests pass → **golden.json is the spec. Fix the code, or argue the label with me.**

## Prompt 2: build

```
Plan agreed, with these changes: <paste pushback>.

Build it:
- Python 3.10+, standard library only.
- `python run.py` (default path data/client-inbox.json) writes:
    out/triage.csv  - one row per email: id, thread, category, route, team,
                      priority, ticket_id, ticket_lookup, ticket_status,
                      pii_redacted, language, draft, reasons
    out/report.md   - review queue grouped by route: P1 escalations first,
                      then drafts (with draft text), team queues, no_reply.
                      Summary counts at the top.
- Package layout as in docs/ARCHITECTURE.md section 10.
- Rules in policy.py as an ordered list of (name, predicate, outcome) so the
  order is visible and every match appends a human-readable reason.
- Drafts: templates per ticket status (scheduled / awaiting_part / malformed_id)
  x language (en / hinglish). Sign-off "Kelvin Home Appliances Support".
  Dates written like "Fri 12 Dec, 2-5 pm".
- Raw PII must never be written to out/ or printed.

Then write tests/test_triage.py (unittest) covering ARCHITECTURE.md section 7,
including a test that checks every email against tests/golden.json.
Run `python run.py` and `python -m unittest -v` and show me both outputs.
```

## Prompt 3: self-review

```
Review your own code against docs/ARCHITECTURE.md. List any place where:
- a draft could contain a date not taken from the ticket export
- raw PII could reach out/ or stdout
- an email could be dropped or produce no row
Fix what you find, re-run the tests, and show the diff.
```
