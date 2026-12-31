import json
import os
import sqlite3
import unittest
from unittest.mock import patch

from studio import connect, submit
from test_knowledge import example
from workflow import change, practice, respond


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)
        self.unit = example("test-route")
        self.case = practice(self.unit)
        self.items = [self.unit, self.case]
        self.payload = dict(key=self.case["key"], version=self.case["version"], reviewer="Morgan")

    def act(self, path, **values):
        return change(self.db, "demo", self.items, {**self.payload, **values}, "/api/" + path)

    def test_case(self):
        self.assertEqual(self.case, practice(self.unit))
        self.assertNotEqual(self.case["version"], practice(example("changed"))["version"])
        self.assertIn("loss_ratio", self.case["prompt"])
        self.assertEqual(self.case["rubric"]["reference_units"][0]["unit_id"], self.unit["key"])

    def test_allocation(self):
        self.act("assign", assignee="Lee")
        with self.assertRaises(ValueError):
            self.act("assign", version="obsolete", assignee="Taylor")
        self.assertEqual(self.db.execute("SELECT assignee FROM assignments").fetchone()[0], "Lee")
        self.act("assign", assignee="")
        self.assertFalse(self.db.execute("SELECT * FROM assignments").fetchall())

    def propose(self):
        submit(self.db, "demo", self.items, dict(**self.payload, section=0, assessment="Investigate",
               rationale="Need baseline", verdict="Revise", replacement="Compare baseline"))

    def test_independent_decision(self):
        self.propose()
        decision = dict(id=1, reason="Correct", outcome="Approved")
        with self.assertRaises(ValueError):
            self.act("decision", reviewer=" MORGAN ", **decision)
        self.act("decision", reviewer="Lee", **decision)
        with self.assertRaises(sqlite3.IntegrityError):
            self.act("decision", reviewer="Taylor", **decision)
        self.assertEqual(self.db.execute("SELECT actor FROM decisions").fetchone()[0], "Lee")

    def test_stale_proposal(self):
        self.propose()
        self.items.clear()
        with self.assertRaises(ValueError):
            self.act("decision", reviewer="Lee", id=1, reason="Old", outcome="Rejected")

    @patch.dict(os.environ, AIKU_LOCAL_MODEL="")
    def test_search(self):
        answer = self.act("chat", question="What evidence?")
        self.assertIn("test-route", answer["answer"])
        self.assertTrue(answer["sources"])
        self.assertFalse(self.act("chat", question="unrelated")["sources"])

    @patch.dict(os.environ, AIKU_LOCAL_MODEL="test")
    @patch("workflow.urlopen")
    def test_model(self, mock):
        mock.return_value.__enter__.return_value.read.return_value = b'{"message":{"content":"See e1"}}'
        result = respond(self.case, self.items, dict(question="Evidence?", history=["Prior", "First"]))
        self.assertEqual(result["answer"], "See e1")
        request = json.loads(mock.call_args.args[0].data)
        self.assertEqual(request["messages"][1]["content"], "Prior")
