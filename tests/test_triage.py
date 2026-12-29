import copy
import datetime as dt
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from opportunity_triage import canonical_url, review, triage

ROOT = Path(__file__).resolve().parents[1]
TODAY = dt.date(2026, 12, 29)


def lead(**changes):
    base = {
        "source": "https://example.org/brief?id=1",
        "title": "Fictional remote licensing brief",
        "evidence": "Synthetic data for testing only.",
        "category": "sync",
        "requires_live_appearance": False,
        "kind": "unknown",
        "advertised_compensation": None,
        "posted": "2026-12-28",
        "ratings": {"credibility": 12, "fit": 20, "pay": 0, "network": 7, "clarity": 6},
        "flags": [],
    }
    return {**base, **changes}


class TriageTests(unittest.TestCase):
    def test_example(self):
        rows = json.loads((ROOT / "examples/intake.json").read_text(encoding="utf-8"))
        answer = review(rows, TODAY)
        self.assertEqual(answer["summary"]["input_rows"], 4)
        self.assertEqual(answer["summary"]["withheld_rows"], 1)
        self.assertEqual(answer["summary"]["reviewable_unique_sources"], 3)
        self.assertEqual(answer["leads"][0]["decision"], "owner_review")
        self.assertTrue(answer["review_only"])

    def test_score(self):
        answer = triage([lead()], TODAY)[0]
        self.assertEqual(answer["score"], 60)
        self.assertEqual(sum(answer["score_breakdown"].values()), 60)
        self.assertIsNone(answer["advertised_compensation"])

    def test_maximum_score(self):
        row = lead(kind="paid", advertised_compensation="USD 100 (fictional)",
                   ratings={"credibility": 20, "fit": 25, "pay": 20, "network": 10, "clarity": 10})
        self.assertEqual(triage([row], TODAY)[0]["score"], 100)

    def test_dates(self):
        for value, recency in [(None, 0), ("2026-12-22", 15), ("2026-12-21", 10),
                               ("2026-12-15", 10), ("2026-12-14", 5),
                               ("2026-11-29", 5), ("2026-11-28", 0)]:
            with self.subTest(value=value):
                self.assertEqual(triage([lead(posted=value)], TODAY)[0]["score_breakdown"]["recency"], recency)
        for value in ["2026-12-30", "20261228", "2026-02-31", 17]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                triage([lead(posted=value)], TODAY)

    def test_dedupe_tracking_and_risk(self):
        rows = [lead(), lead(source="https://EXAMPLE.org:443/brief?id=1&utm_source=feed#more",
                             flags=["upfront_fee"])]
        answer = triage(rows, TODAY)
        self.assertEqual(len(answer), 1)
        self.assertEqual(answer[0]["duplicate_count"], 1)
        self.assertEqual(answer[0]["decision"], "hold_for_review")
        self.assertEqual(answer[0]["flags"], ["upfront_fee"])

    def test_dedupe_compensation_conflict(self):
        paid = lead(kind="paid", advertised_compensation="USD 100 (fictional)")
        self.assertIn("conflicting_compensation", triage([lead(), paid], TODAY)[0]["flags"])

    def test_duplicate_category_conflict(self):
        self.assertIn("conflicting_category", triage([lead(), lead(category="radio")], TODAY)[0]["flags"])

    def test_duplicate_conservative_score(self):
        row = lead()
        row["ratings"]["fit"] = 2
        result = triage([lead(), row], TODAY)[0]
        self.assertEqual(result["score"], 42)
        self.assertEqual(sum(result["score_breakdown"].values()), 42)

    def test_preserves_meaningful_query(self):
        self.assertEqual(canonical_url("https://example.org/x?id=7&gclid=8&i=1&i=2"),
                         "https://example.org/x?id=7&i=1&i=2")

    def test_normalizes_hostname(self):
        self.assertEqual(canonical_url("https://EXAMPLE.org.:443"), "https://example.org/")

    def test_bad_url(self):
        for value in ("http://example.org/x", "https://user@example.org/x", "https://example.org/a b",
                      "https://localhost", "https://example.local", "https://192.168.1.1/x",
                      "https://[::1]/", "https://example.org:99/", "https://a%2fb.example.org",
                      "https://example.org/\x7f", "https://example.org\\x", "https://a..example.org",
                      "https://example.org/?"+ "&".join("q=1" for _ in range(51)), ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                canonical_url(value)

    def test_pay_checks(self):
        row = lead()
        row["ratings"]["pay"] = 10
        with self.assertRaises(ValueError):
            triage([row], TODAY)
        row.update(kind="paid", advertised_compensation="USD 100 (fictional)")
        self.assertEqual(triage([row], TODAY)[0]["score"], 70)

    def test_bad_ratings_and_flags(self):
        for patch_args in [dict(flags="fake_engagement"), dict(flags=["imaginary"]),
                           dict(kind=[]), dict(ratings={}), dict(ratings={**lead()["ratings"], "fit": True}),
                           dict(ratings={**lead()["ratings"], "fit": 26}), dict(title=" ")]:
            with self.subTest(patch=patch_args), self.assertRaises(ValueError):
                triage([lead(**patch_args)], TODAY)

    def test_appearance_scope(self):
        for patch_args in (dict(category="showcase"), dict(category="unknown"),
                           dict(requires_live_appearance=True), dict(requires_live_appearance=None),
                           dict(requires_live_appearance=0), dict(title="Now booking live gigs")):
            with self.subTest(patch=patch_args):
                self.assertEqual(triage([lead(**patch_args)], TODAY), [])
        without = lead()
        del without["requires_live_appearance"]
        self.assertEqual(triage([without], TODAY), [])

    def test_scope_conflict_removes_duplicate(self):
        for rows in ([lead(), lead(category="showcase")], [lead(category="showcase"), lead()]):
            with self.subTest():
                result = review(rows, TODAY)
                self.assertEqual(result["leads"], [])
                self.assertEqual(result["summary"]["eligible_sources_removed_by_conflicting_scope"], 1)

    def test_priority_and_nonmutation(self):
        raw = [lead(source="https://example.org/b", flags=["upfront_fee"]),
               lead(source="https://example.org/a", ratings={**lead()["ratings"], "fit": 1})]
        backup = copy.deepcopy(raw)
        answer = triage(raw, TODAY)
        self.assertEqual(answer[0]["source"], "https://example.org/a")
        self.assertEqual(raw, backup)

    def test_empty_and_limits(self):
        self.assertEqual(triage([], TODAY), [])
        for bad in ({}, [None], [lead()] * 501):
            with self.subTest(type=type(bad)), self.assertRaises(ValueError):
                triage(bad, TODAY)

    def test_no_network(self):
        with patch.object(socket, "socket", side_effect=AssertionError("network forbidden")):
            self.assertEqual(len(triage([lead()], TODAY)), 1)

    def test_cli_output_and_input_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "private-input.json"
            original = json.dumps([lead()]).encode()
            path.write_bytes(original)
            proc = subprocess.run([sys.executable, str(ROOT / "opportunity_triage.py"), str(path),
                                  "--as-of", TODAY.isoformat()], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(proc.stdout)["leads"][0]["score"], 60)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(d).iterdir()), [path])

    def test_cli_rejects_bad_json_and_large_input(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "private-input.json"
            for content in (b'{"x":1,"x":2}', b'[NaN]', b'not json', b' ' * 1_048_577):
                with self.subTest(size=len(content)):
                    path.write_bytes(content)
                    p = subprocess.run([sys.executable, str(ROOT / "opportunity_triage.py"), str(path)],
                                       capture_output=True, text=True)
                    self.assertEqual(p.returncode, 2)
                    self.assertEqual(p.stdout, "")
                    self.assertNotIn(str(path), p.stderr)

    def test_cli_missing_file_privacy(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "private-input.json"
            p = subprocess.run([sys.executable, str(ROOT / "opportunity_triage.py"), str(path)],
                              capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)
            self.assertNotIn(str(path), p.stderr)


if __name__ == "__main__":
    unittest.main()
