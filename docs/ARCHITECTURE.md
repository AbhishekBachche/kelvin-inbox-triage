# Kelvin Home Appliances: Support Inbox Triage. Plan and Architecture

*Status: v1 design, before the build. Author: Forward Deployed Engineering.*

---

## 1. The situation

**What the client asked for**
- AI reads every incoming email and replies to the customer automatically.
- It goes live by Monday.
- "Just send it all to the model."
- Volume is about 1,800 emails a week, handled by 3 people.

**What their data shows (24 emails, 13 tickets, Thu 11 Dec)**

| Finding | Evidence | Consequence |
|---|---|---|
| Most emails are "where is my technician?" | 14 of 24 ask about a service request | One job, answered from ticket data, covers most of the volume |
| Some emails a bot must never answer | m03 consumer-forum threat, m11 burning smell, m20 cash demand by a technician | A wrong auto-reply becomes a legal, safety or brand incident |
| Not everything is customer support | m06 supplier invoice, m16 sales pitch | "Reply to every email" would reply to a vendor's accounts team |
| Sensitive personal data in the emails | m08 Aadhaar number, m03 phone number | "Send it all to the model" sends identity data to a third party. DPDP Act exposure |
| The ticket data is a stale snapshot | Export taken 07:00. SR-40112 shows "scheduled 10–13", yet by 12:22 (3rd email) nobody had called | An auto-reply would repeat "technician coming 10–1" to a customer who has chased three times and the snapshot can't say whether the technician is still coming |
| Ticket data is incomplete or messy | SR-40160 missing from export. "SR-4011" is a typo. "sr 40133" in loose format. Closed tickets still disputed (m03, m20) | The system has to handle "I don't know" without guessing |
| Repeat emails about the same ticket | SR-40112 ×3, SR-40099 ×2 | Group by ticket and send one reply, not three |
| Mixed languages | m04 and m24 in Hinglish | Reply in the customer's language |
| No data for refunds | m02, m18 (KH- orders) | We can't answer these, so they go to the returns team |

**FDE read:** the underlying problem isn't "we need AI replies". Customers don't know when the technician is coming. The fastest win is answering those questions from ticket data. The bigger win, in phase 3, is sending visit updates to customers before they write in.

---

## 2. Scope of v1 (what goes in front of the team on Monday)

**Goal:** triage 100% of the inbox, and draft correct replies for service-status questions. **A person approves every reply before it is sent.**

| In scope | Out of scope for v1 (and why) |
|---|---|
| Classify and route all emails | Auto-send. It has to earn trust first (see §8) |
| Draft status replies from ticket data | Refund answers. No refund data provided |
| Redact personal data before anything is stored or sent | Writing to the ticket system (cancel, reassign). Read-only until access is agreed |
| Group repeat emails by ticket | Reading attachments |
| English + Hinglish templates | Free-text LLM replies on facts. Too much risk of made-up answers |
| Review queue (CSV + Markdown) | Helpdesk integration. Phase 2 |

---

## 3. Key design decisions

| # | Decision | Why | Alternative rejected |
|---|---|---|---|
| D1 | **Human approves every send in v1** | 6/24 emails would be harmful if auto-answered. The team needs evidence before trusting the system | Auto-send everything (the client's ask) |
| D2 | **Facts come from data, never from a model** | Ticket dates must be exact. Templates can't make things up | LLM writing the whole reply |
| D3 | **Rules first, fail closed** | Every risk rule is readable and testable. Anything unrecognised goes to a person | LLM-only classification. Can't be checked by a test |
| D4 | **Redact before anything else** | Personal data never reaches logs, outputs or any model | Trusting the model vendor's data terms |
| D5 | **Check how fresh the data is** | Compare the slot against the email time. If the slot has passed, escalate instead of quoting it | Quoting the export as-is |
| D6 | **Group by ticket, one decision per thread** | No triple replies. The latest message decides the route | Handling each email on its own |
| D7 | **LLM optional, behind a flag, phase 2** | Useful for fuzzy intent and tone, given only redacted text, never as the source of facts | Making the API a hard dependency |
| D8 | **No external dependencies in v1** | `python run.py` works anywhere. Reviewers can run it in seconds | Frameworks, vector DBs |

---

## 4. Architecture

```mermaid
flowchart LR
    A[Inbox JSON<br/>later: helpdesk API] --> B[Ingest &<br/>Normalise]
    B --> C[PII Redactor<br/>Aadhaar, phone, email]
    C --> D[Entity Extractor<br/>SR-#, KH-#, language]
    D --> E[Ticket Lookup<br/>export snapshot<br/>later: live FSM API]
    E --> F[Thread Grouper<br/>by ticket]
    F --> G[Policy Engine<br/>ordered rules, fail closed]
    G --> H{Router}
    H -->|draft_for_approval| I[Template Drafter<br/>EN / Hinglish]
    H -->|escalate| J[Priority queue<br/>supervisor]
    H -->|route_to_team| K[Team queues<br/>dispatch / returns / warranty]
    H -->|no_reply| L[Forward / archive]
    I & J & K & L --> M[Review Queue<br/>triage.csv + report.md]
    M --> N[Agent approves / edits / rejects]
    N -.feedback.-> O[(Decision log<br/>edit rate per category)]
```

### Components

| Module | Responsibility | Key behaviour |
|---|---|---|
| `ingest.py` | Load JSON, normalise text and timestamps | Timezone-aware datetimes |
| `redact.py` | Mask personal data | `4521 8890 1234` → `[AADHAAR]`, `+91 90000 11223` → `[PHONE]`. Sets the `pii_found` flag |
| `extract.py` | Pull out IDs and language | Regex catches `SR-40112`, `sr 40133`, `SR 40133`. Flags `SR-4011` as **malformed** (not 5 digits). Hinglish detected by keyword list |
| `tickets.py` | Look up tickets | Returns `found / not_found / malformed`. Exposes `status`, `visit_date`, `slot`, `slot_passed(at)` |
| `threads.py` | Group emails by ticket | Counts follow-ups. The latest message drives the decision |
| `policy.py` | Ordered rules, first match wins | See §5. Default is `route_to_team: triage` |
| `drafter.py` | Fill templates | Only for `draft_for_approval`. One template per ticket status × language |
| `report.py` | Write outputs | `out/triage.csv` (machine), `out/report.md` (human review queue) |
| `run.py` | One command, end to end | `python run.py [path]` |

### Output contract (one row per email)

```json
{
  "id": "m05",
  "thread": "SR-40087",
  "category": "service_status",
  "route": "draft_for_approval | escalate | route_to_team | no_reply",
  "team": "dispatch | returns | warranty | supervisor | accounts | null",
  "priority": "P1 | P2 | P3",
  "ticket": {"id": "SR-40087", "lookup": "found", "status": "scheduled"},
  "pii_redacted": false,
  "language": "en",
  "draft": "Hi, your Split AC service (SR-40087) is scheduled for Sat 12 Dec, 2–5 pm…",
  "reasons": ["ticket found", "status scheduled", "slot in future"]
}
```

Every row has `reasons`. The team always sees *why*, which is what lets them trust it.

---

## 5. Policy engine: ordered rules (first match wins, fail closed)

| Order | Rule | Signal | Route | Team / priority |
|---|---|---|---|---|
| 1 | Not a customer | invoice / overdue / Pvt Ltd; partnership / "15 minutes" | `no_reply` | accounts / sales-ignore |
| 2 | Safety | burning, smoke, smell, shock, fire, spark | `escalate` | supervisor, **P1** |
| 3 | Staff misconduct | rude, cash, extra money, bribe, misbehave | `escalate` | supervisor, **P1** |
| 4 | Legal / repeat failure | consumer forum, court, lawyer, "third visit", AGAIN + closed ticket | `escalate` | supervisor, **P1** |
| 5 | Missed slot / repeat chaser | slot passed at email time, OR ≥2 follow-ups on same ticket and slot today | `escalate` | dispatch, **P1** |
| 6 | Refund | refund, money back, KH- order | `route_to_team` | returns |
| 7 | Action requested | cancel, reschedule | `route_to_team` | dispatch (draft confirmation only after the action is done) |
| 8 | Documents / warranty | warranty, attached, Aadhaar | `route_to_team` | warranty |
| 9 | Status: ID malformed | `SR-\d{1,4}` | `draft_for_approval` | asks for the correct number |
| 10 | Status: not in export | well-formed but not found | `route_to_team` | dispatch (**never invent a date**) |
| 11 | Status: unassigned | status `unassigned` | `route_to_team` | dispatch (needs assignment, not a reply) |
| 12 | Status: answerable | scheduled (future slot) / awaiting_part | `draft_for_approval` | — |
| 13 | Fallback | anything else | `route_to_team` | triage (human) |

PII redaction runs **before** all rules and never changes the route by itself.

---

## 6. Expected result on the sample (golden set, written by hand *before* coding)

| Route | Emails | Count |
|---|---|---|
| `draft_for_approval` | m05, m09, m10, m12, m14 (ask for correct #), m17, m19, m22 (same thread as m12), m24 (Hinglish) | **9** |
| `escalate` | m01, m07, m15 (SR-40112 missed slot, 3 chasers), m03 (legal), m11 (safety), m20 (misconduct) | **6** |
| `route_to_team` | m02, m18 (returns), m04 (dispatch: unassigned), m08 (warranty, PII redacted), m13 (dispatch: cancel), m21 (dispatch: SR-40160 not found), m23 (installation) | **7** |
| `no_reply` | m06 (forward to accounts), m16 (sales pitch) | **2** |

**Takeaway for the client:** about 37% can be drafted safely today, 25% must reach a person fast, and the rest need a team rather than a reply. "Reply to everything automatically" would have sent at least 6 harmful replies in a single day.

---

## 7. Test strategy

The golden set in §6 is the spec. Tests focus on **the failures that would hurt the client**:

| Test | Protects against |
|---|---|
| `test_never_draft_high_risk`: m03, m11, m20 → `escalate`, `draft is None` | Bot replying to a legal threat, a safety hazard or misconduct |
| `test_pii_never_in_output`: Aadhaar/phone not present anywhere in CSV/MD | Data protection breach |
| `test_no_invented_dates`: SR-4011 and SR-40160 drafts contain no date | Made-up appointments |
| `test_missed_slot_escalates`: SR-40112 thread (3 chasers, same-day slot) → escalate; slot-end boundary tested separately | Quoting a slot to a customer it has already failed |
| `test_all_messages_have_output`: 24 in → 24 rows, every row has `reasons` | Silently dropped emails |
| `test_golden_routes`: full table §6 | Regressions when rules change |

Runs on the standard library `unittest`: `python -m unittest`.

---

## 8. Path to production (what I'd propose after Monday)

**Rollout in gated phases. Auto-send is earned per category, never switched on globally.**

| Phase | When | What | Gate to move on |
|---|---|---|---|
| 0. Shadow | Week 1 | Runs on the live inbox, team works as usual and compares | Routing matches human judgement ≥95% on 500 emails |
| 1. Draft & approve | Weeks 2–4 | Team approves or edits drafts in the helpdesk | Status drafts sent **unedited ≥95%**, zero high-risk misroutes |
| 2. Auto-send, one category | Month 2 | Auto-send only "status: scheduled, future slot, live data" | Live ticket API in place (no snapshots), daily sample audit |
| 3. Proactive | Month 2–3 | SMS/WhatsApp visit confirmation + "technician on the way" | Should cut the biggest category at source |

**Integrations needed from the client:** helpdesk API (Freshdesk/Zendesk/Gmail), **live** field-service ticket API, a returns/refund status source, and a named supervisor for P1 escalations.

### Scale: 1,800 emails a week
- About 260/day, about 11/hour at peak. A single small worker or a scheduled function is enough. No queueing infrastructure needed.
- **Rules + templates:** compute cost is effectively zero.
- **With an LLM in phase 2** (redacted text, small model, classification only, about 700 tokens per email): about 1.3M tokens a week. At small-model rates that is a few dollars a week (check current provider pricing at build time).
- **The real economics are staff time** (assumptions to validate with the client):
  - about 40% draftable → 720/week
  - writing a reply by hand: about 3 min. Approving a correct draft: about 30 s
  - about 30 staff-hours a week saved, roughly one FTE, without taking any risk on the dangerous 25%

### How the team reviews and comes to trust it
- Every item shows its route, its **reasons**, and the ticket facts it used.
- Agents approve, edit or reject in one click. Every edit is logged.
- Weekly dashboard per category: unedited-send rate, re-route rate, misses on high-risk emails.
- Auto-send for a category is switched on only when its numbers pass the gate, and it can be switched off instantly.
- A daily random sample of auto-sent replies gets a human audit.

---

## 9. Risks and open questions for the client

1. **Live ticket data:** can we get API access? Without it, status replies can be wrong within hours.
2. **Refunds:** where does refund status live? Two of 24 emails are refunds, and we have no data for them.
3. **Escalation owner:** who owns P1 escalations (safety, misconduct, legal), and what is the SLA?
4. **Model use and data:** do they have a policy on sending customer data to a model provider? We redact by default.
5. **Ticket write-back:** can the system cancel or reschedule, or is it read-only? m13 needs an action, not just a reply.
6. **Closed but disputed:** SR-39877 and SR-40093 are closed but the customers are still unhappy. Does closing a ticket need sign-off from the customer?

---

## 10. Build plan for the 60-minute take-home

| Min | Step | Output |
|---|---|---|
| 0–10 | Read data, write golden set (§6) | `tests/golden.json` |
| 10–15 | Give Codex this doc + the brief, ask for its plan, **push back** (no LLM for facts, fail closed, redact first) | Agreed plan |
| 15–40 | Build pipeline modules + `run.py` | `out/triage.csv`, `out/report.md` |
| 40–50 | Tests from §7, fix until green | `python -m unittest` passes |
| 50–60 | Client note (<1 page) + README (how to run, what I'd change, where I stopped) | `NOTE_TO_CLIENT.md`, `README.md` |

### Repository layout
```
kelvin-auto-reply/
├── README.md               # one command, what it does, what I'd change
├── NOTE_TO_CLIENT.md       # < 1 page
├── run.py                  # python run.py [data/client-inbox.json]
├── triage/
│   ├── ingest.py  redact.py  extract.py  tickets.py
│   ├── threads.py policy.py  drafter.py  report.py
├── tests/
│   ├── golden.json
│   └── test_triage.py
├── data/client-inbox.json
├── docs/ARCHITECTURE.md
└── out/                    # generated, committed so reviewers can see results
```

### One thing I'd change with more time
Replace keyword risk rules with **rules + a small redacted-text classifier as a second opinion**. Whenever they disagree, the email goes to a person. Keywords miss paraphrases ("I'll see you in court" vs. "consumer forum"). A classifier alone can't be checked by a test. Using both, and sending disagreements to a person, gives recall without losing control.
