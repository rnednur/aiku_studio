import json
import unittest

from studio import connect, submit
from test_knowledge import example
from triage import analyze, conflicts, update


class TriageTest(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)
        self.item = example("route")
        self.items = [self.item]
        self.trace = dict(trace_id="run-01", bundle_id="demo", bundle_version="v1",
                          outcome="failed", key="example", version=self.item["version"],
                          tools=["read_metric"])

    def state(self, assignments=()):
        reviews = [dict(r) for r in self.db.execute(
            "SELECT reviews.*,trace_id,NULL AS outcome FROM reviews LEFT JOIN review_trace ON id=review_id")]
        for r in reviews:
            r["snapshot"] = json.loads(r["snapshot"])
        result = analyze(self.db, "pilot", self.items, reviews, assignments)
        return result["triage"]["example"], reviews

    def test_trace_ranking(self):
        self.assertEqual(self.state()[0]["score"], 5)
        update(self.db, "pilot", self.items, dict(trace=self.trace), "/api/trace")
        self.assertEqual(self.state()[0]["score"], 40)
        self.item["version"] = "changed"
        self.assertEqual(self.state()[0]["traces"], [])

    def test_reject_stale_or_raw(self):
        for changes in [dict(version="old"), dict(query="private"), dict(tools=["raw query"]),
                        dict(outcome="unknown")]:
            with self.assertRaises(ValueError):
                update(self.db, "pilot", self.items, dict(trace={**self.trace, **changes}), "/api/trace")

    def test_proposal_and_rollback(self):
        proposal = dict(key="example", version=self.item["version"], reviewer="Lee", section=1,
                        rationale="Include baseline", replacement="Check baseline", verdict="Revise",
                        trace_id="run-01")
        with self.assertRaises(ValueError):
            submit(self.db, "pilot", self.items, proposal)
        self.assertFalse(self.state()[1])
        update(self.db, "pilot", self.items, dict(trace=self.trace), "/api/trace")
        submit(self.db, "pilot", self.items, proposal)
        signals, reviews = self.state()
        self.assertEqual(signals["score"], 45)
        self.assertIn("+Check baseline", reviews[0]["diff"])
        self.assertEqual(reviews[0]["trace"], self.trace)

    def test_domain_and_load(self):
        for reviewer in ["Avery", "Lee"]:
            update(self.db, "pilot", self.items, dict(domain="sample", reviewer=reviewer), "/api/profile")
        self.assertEqual(self.state()[0]["suggested"], "Avery")
        assignment = dict(recipe="example", version=self.item["version"], assignee="Avery")
        self.assertEqual(self.state([assignment])[0]["suggested"], "Lee")
        self.assertFalse(analyze(self.db, "other", self.items, [], [])["profiles"])

    def test_opposing_equality(self):
        other = example("second")
        other["key"] = "second"
        for i, item in enumerate([self.item, other]):
            item["sections"][1]["body"] = f"Test\n\nUnit: flag\nOp: eq\nValue: {i}"
        self.assertEqual(conflicts([self.item, other])["example"][0]["peers"], ["second"])
        other["domain"] = "other"
        self.assertFalse(conflicts([self.item, other]))
