import copy
import json
from pathlib import Path
import tempfile
import unittest

from benchmark import load_suite
from scenarios import handle
from studio import connect

try:
    from aiku.core import evaluate
except ImportError:
    evaluate = None


def candidate(key, pack):
    condition = dict(metric=key, op="eq", unit="flag", value=1, max_age_seconds=60)
    return dict(key=key, version="hash", revision="1.0.0", domain=pack, title="Test "+key,
                sections=[dict(required=True, condition=condition)])


@unittest.skipUnless(evaluate, "Install AIKU to test the predicate engine")
class ScenarioTest(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)
        self.items = [candidate("signal", "ran"), candidate("loss", "transport")]
        self.case = dict(title="Slow data", prompt="What would you check?", expected="insufficient_evidence",
            rationale="Compare delivery", refs=[dict(key=i["key"],version=i["version"]) for i in self.items],
            observations=[dict(metric="signal", value=1, age=0, text="Weak signal"),
                          dict(metric="loss", value=0, age=0, text="No loss")])
        self.cid = self.call("create", **self.case)["id"]

    def call(self, op, **data):
        return handle(self.db, "pilot", self.items, dict({"op":op, "reviewer":"Sam"}, **data))

    def step(self, stage, **kwargs):
        return self.call("step", id=self.cid, attempt=1, stage=stage, reasoning="Check delivery",
                         disposition="insufficient_evidence", **kwargs)

    def test_progressive_replay(self):
        first = self.call("start", id=self.cid)
        self.assertNotIn("No loss", json.dumps(first))
        self.assertNotIn("baseline", first)
        self.assertNotIn("expected", first)
        with self.assertRaises(ValueError):
            self.step(0, reviewer="Different")
        self.assertEqual(len(self.step(0)["observations"]), 2)
        with self.assertRaises(ValueError):
            self.step(0)
        final = self.step(1)
        self.assertEqual(final, self.call("open", id=self.cid, attempt=1))
        self.assertEqual(final["baseline"][0][0]["checks"][0]["state"], "true")
        self.assertEqual(final["baseline"][0][1]["checks"][0]["state"], "unknown")
        self.assertEqual(final["baseline"][1][1]["checks"][0]["state"], "false")
        self.assertFalse(self.call("start", id=self.cid)["steps"])
        with self.assertRaises(ValueError):
            self.step(2)

    def test_regression(self):
        self.assertFalse(self.call("regress", id=self.cid)["differences"])
        self.items[0]["version"] = "updated"
        self.assertEqual(self.call("regress", id=self.cid)["changed"], ["signal"])
        self.items[0]["sections"][0]["condition"]["value"] = 0
        self.assertEqual(len(self.call("regress", id=self.cid)["differences"]), 2)
        self.items.pop()
        with self.assertRaises(ValueError):
            self.call("regress", id=self.cid)

    def test_stale_observation(self):
        self.case["observations"][1]["age"] = 61
        self.call("create", **self.case)
        payload = self.db.execute("SELECT payload FROM scenarios WHERE id=2").fetchone()[0]
        self.assertEqual(json.loads(payload)["baseline"][1][1]["checks"][0]["reason"], "stale observation")

    def test_export(self):
        suite = self.call("export")
        self.assertNotIn("reference_units", json.dumps(suite["tasks"]))
        with tempfile.TemporaryDirectory() as tmp:
            for name, value in suite.items():
                (Path(tmp) / (name+".json")).write_text(json.dumps(value))
            cases = load_suite(Path(tmp))
        self.assertEqual(cases[0]["rubric"]["expected_disposition"], self.case["expected"])
        self.assertEqual(len(cases[0]["rubric"]["reference_units"]), 2)
        self.assertNotIn("Sam", json.dumps(suite))

    def test_invalid_and_stale(self):
        for patch in [dict(metric="unrelated"), dict(metric="signal"), dict(value=True), dict(age=-2)]:
            case = copy.deepcopy(self.case)
            case["observations"][1].update(patch)
            with self.assertRaises(ValueError):
                self.call("create", **case)
        self.items[0]["version"] = "new"
        with self.assertRaises(ValueError):
            self.call("create", **self.case)
        with self.assertRaises(ValueError):
            handle(self.db, "other", self.items, dict(op="start", id=self.cid, reviewer="Sam"))
