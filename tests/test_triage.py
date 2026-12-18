"""Regression tests for routing, privacy, and reproducible ticket facts."""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from run import triage
from triage.extract import extract
from triage.ingest import Ticket
from triage.redact import redact
from triage.report import write_outputs
from triage.tickets import slot_passed

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/client-inbox.json"


class TriageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = triage(str(INPUT))
        cls.by_id = {r["id"]: r for r in cls.rows}

    def test_golden_routes(self):
        golden = json.loads((ROOT / "tests/golden.json").read_text())
        self.assertEqual(set(self.by_id), set(golden) - {"_note"})
        for message_id, expected in golden.items():
            if message_id == "_note":
                continue
            with self.subTest(message_id=message_id):
                row = self.by_id[message_id]
                for field, key in (("route", "route"), ("team", "team"), ("ticket_id", "ticket")):
                    self.assertEqual(row[field], expected[key])

    def test_never_draft_high_risk(self):
        for message_id in ("m03", "m11", "m20"):
            with self.subTest(message_id=message_id):
                row = self.by_id[message_id]
                self.assertEqual(row["route"], "escalate")
                self.assertEqual(row["priority"], "P1")
                self.assertIsNone(row["draft"])

    def test_pii_never_in_output(self):
        self.assertTrue(self.by_id["m03"]["pii_redacted"])
        self.assertTrue(self.by_id["m08"]["pii_redacted"])
        with tempfile.TemporaryDirectory() as directory:
            write_outputs(self.rows, directory)
            for name in ("triage.csv", "report.md"):
                content = (Path(directory) / name).read_text()
                for value in ("4521 8890 1234", "+91 90000 11223", "9000011223"):
                    self.assertNotIn(value, content)
        self.assertEqual(redact("test@example.com").text, "[EMAIL]")

    def test_no_invented_dates(self):
        self.assertEqual(self.by_id["m14"]["ticket_lookup"], "malformed")
        self.assertIn("correct service request number", self.by_id["m14"]["draft"])
        self.assertEqual(self.by_id["m21"]["ticket_lookup"], "not_found")
        self.assertIsNone(self.by_id["m21"]["draft"])
        self.assertIn("not yet confirmed", self.by_id["m10"]["draft"])

    def test_missed_slot_escalates(self):
        ticket = Ticket("SR-40112", "Split AC", "scheduled", "2026-12-11", "10:00-13:00")
        self.assertFalse(slot_passed(ticket, datetime.fromisoformat("2026-12-11T12:22:00+05:30")))
        self.assertTrue(slot_passed(ticket, datetime.fromisoformat("2026-12-11T13:00:00+05:30")))
        for message_id in ("m01", "m07", "m15"):
            self.assertEqual(self.by_id[message_id]["route"], "escalate")
            self.assertIn("3 messages", self.by_id[message_id]["reasons"])

    def test_all_messages_have_output(self):
        self.assertEqual(len(self.rows), 24)
        self.assertTrue(all(row["reasons"] for row in self.rows))

    def test_loose_id_and_hinglish(self):
        self.assertEqual(extract("sr 40133 kab hoga").ticket_id, "SR-40133")
        self.assertTrue(extract("SR-4011").malformed)
        self.assertEqual(self.by_id["m24"]["language"], "hinglish")
        self.assertIn("Aapki", self.by_id["m24"]["draft"])
        self.assertIn("Mon 14 Dec, 2-5 pm", self.by_id["m24"]["draft"])

    def test_one_actionable_draft_per_thread(self):
        self.assertEqual(self.by_id["m12"]["thread"], self.by_id["m22"]["thread"])
        self.assertIsNone(self.by_id["m12"]["draft"])
        self.assertIsNotNone(self.by_id["m22"]["draft"])

    def test_unknown_fails_closed(self):
        source = json.loads(INPUT.read_text())
        source["inbox"] = [{"id": "m99", "received": "2026-12-11T09:00:00+05:30",
                            "subject": "Hello", "body": "Something unrelated"}]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text(json.dumps(source))
            row = triage(str(path))[0]
        self.assertEqual((row["route"], row["team"]), ("route_to_team", "triage"))
        self.assertIsNone(row["draft"])

    def test_redaction_formats(self):
        # Every format is masked AND labelled correctly; IDs we need are kept.
        cases = {
            "call +919000011223": "call [PHONE]",
            "call +91 90000 11223": "call [PHONE]",
            "call 90000-11223": "call [PHONE]",
            "Aadhaar 4521-8890-1234": "Aadhaar [AADHAAR]",
            "Aadhaar 452188901234": "Aadhaar [AADHAAR]",
            "mail a.b@example.com": "mail [EMAIL]",
            "SR-40112 KH-77821": "SR-40112 KH-77821",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(redact(raw).text, expected)


if __name__ == "__main__":
    unittest.main()
