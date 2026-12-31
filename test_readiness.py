import unittest

from readiness import dashboard, record
from studio import connect, submit
from test_knowledge import example
from workflow import practice


class ReadinessTest(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)
        self.unit = example("synthetic.pilot")
        self.items = [self.unit, practice(self.unit)]
        self.scope = dict(vendor="Test", product="Example", release="1", technology="NR")
        self.base = dict(key=self.unit["key"], version=self.unit["version"], reviewer="Lee")

    def stats(self):
        return dashboard(self.db, "pilot", self.items, self.scope)["stats"]["example"]

    def vote(self, section, reviewer="Lee", verdict="Accept"):
        submit(self.db, "pilot", self.items, dict(self.base, section=section, reviewer=reviewer,
               verdict=verdict, replacement="", rationale="Synthetic review"))

    def attest(self, gate, **kw):
        record(self.db, "pilot", self.items, dict(self.base, gate=gate, scope=self.scope,
               reference="synthetic-1", **kw))

    def accept(self):
        for i in range(len(self.unit["sections"])):
            self.vote(i)

    def test_ladder(self):
        self.assertEqual(self.stats()["level"], 1)
        self.assertEqual(self.stats()["mapped"], 0)
        self.assertEqual(self.stats()["linked"], 1)
        self.accept()
        self.assertEqual(self.stats()["level"], 2)
        self.attest("mapping/1")
        for level, gate in enumerate(["data", "operations", "policy"], 3):
            self.attest(gate)
            self.assertEqual(self.stats()["level"], level)
        self.attest("mapping/1", withdraw=True)
        self.assertEqual(self.stats()["level"], 2)
        self.attest("mapping/1")
        self.assertEqual(self.stats()["level"], 2)
        self.attest("data")
        self.assertEqual(self.stats()["level"], 3)

    def test_scope(self):
        self.attest("mapping/1")
        self.scope["release"] = "2"
        self.assertFalse(self.stats()["log"])
        self.scope["release"] = "1"
        self.unit["version"] = "new"
        self.assertFalse(self.stats()["log"])
        with self.assertRaises(ValueError):
            self.attest("data")

    def test_disagreement(self):
        self.accept()
        self.vote(0, " LEE ")
        self.assertEqual(self.stats()["compared"], 0)
        self.vote(0, "Jules")
        self.vote(1, "Jules", "Need evidence")
        result = self.stats()
        self.assertEqual((result["agreed"], result["compared"]), (1, 2))
        self.assertEqual(result["disagreements"], [1])
        self.assertEqual(result["level"], 1)

    def test_unlinked(self):
        self.unit["sections"][1]["bound"] = False
        self.accept()
        for gate in ["mapping/1", "data", "operations", "policy"]:
            self.attest(gate)
        self.assertEqual(self.stats()["level"], 2)
        self.unit["sections"][-1]["body"] = ""
        self.assertEqual(self.stats()["level"], 0)

    def test_bad_gate(self):
        with self.assertRaises(ValueError):
            self.attest("mapping/0")
        with self.assertRaises(ValueError):
            self.attest("auto")

    def test_exclude_practice(self):
        self.assertEqual(list(dashboard(self.db,"pilot",self.items)["stats"]), ["example"])

    def test_safety(self):
        self.accept()
        self.db.execute("INSERT INTO traces VALUES(?,?,?,?,?)",
                        ("pilot","unsafe",self.unit["key"],self.unit["version"],'{"outcome":"unsafe"}'))
        self.assertTrue(self.stats()["unsafe"])
        self.assertEqual(self.stats()["level"], 1)
