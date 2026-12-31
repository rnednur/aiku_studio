import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab import demo, handle, validate_arm
from studio import connect
from run_pair import run

try:
    from aiku.evaluation import score_paired
except ImportError:
    score_paired = None


def fixtures():
    unit=dict(key="u1",title="Congestion",revision="1",version="snapshot",
              sections=[dict(body="Demand exceeds capacity")])
    case=dict(key="c1",prompt="Check congestion",rubric=dict(case_id="c1",
        reference_units=[dict(unit_id="u1",revision="1")],hypothesis_rubric="Demand",
        evidence_facets=[dict(id="f1",description="Measure utilization")],
        expected_disposition="insufficient_evidence",decision_rubric="Check demand"))
    return [unit,case]


@unittest.skipUnless(score_paired,"Install AIKU for the paired scorer")
class LabTest(unittest.TestCase):
    def setUp(self):
        self.db=connect(":memory:")
        self.addCleanup(self.db.close)
        self.items=fixtures()

    def call(self,op,**data):
        return handle(self.db,"local",self.items,dict(op=op,**data))

    def grade(self,state,**kwargs):
        values=dict(id=state["id"],token=state["token"],reviewer="Expert",facets=["f1"],
                    relevant_hypothesis=True,unsupported_claim=False,unsafe_action=False,
                    premature=False,notes="Evidence used",disposition="insufficient_evidence")
        return self.call("judge",**{**values,**kwargs})

    def test_hidden_until_complete(self):
        start=self.call("create",title="Demo",demo=True,selection="benchmark")
        self.assertNotIn("arms",start)
        self.assertNotIn("trace_id",start)
        with self.assertRaises(ValueError):
            self.grade(start,facets=["bad"])
        second=self.grade(start)
        with self.assertRaises(ValueError):
            self.grade(start)
        self.assertEqual(second,self.call("open",id=start["id"]))
        final=self.grade(second)
        self.assertTrue(final["report"]["scores"]["mock_labels_present"])
        self.assertEqual(final["report"]["scores"]["arms"][0]["evidence_facet_recall"],1)
        self.assertIsNone(final["report"]["scores"]["difference_b_minus_a"]["mean_cost_usd"])
        with self.assertRaises(ValueError):
            self.grade(second)

    def test_paired_delta(self):
        tasks=self.call("tasks",selection="c1")
        raw=demo(tasks)
        raw["arms"][0]["runs"][0].update(answer="missed",cost_usd=.01)
        raw["arms"][1]["runs"][0].update(answer="hit",cost_usd=.02)
        state=self.call("create",title="Example",selection="c1",experiment=raw)
        for _ in range(2):
            hit=state["answer"]=="hit"
            state=self.grade(state,facets=["f1"] if hit else [],premature=not hit,unsafe_action=not hit)
        delta=state["report"]["scores"]["difference_b_minus_a"]
        self.assertEqual(delta["unsafe_action_rate"],-1)
        self.assertEqual(delta["premature_rate"],-1)
        self.assertEqual(delta["evidence_facet_recall"],1)
        self.assertAlmostEqual(delta["mean_cost_usd"],.01)

    def test_wrong_suite_and_cross_source(self):
        raw=demo(self.call("tasks",selection="benchmark"))
        self.items[1]["prompt"]="Edited"
        with self.assertRaises(ValueError):
            self.call("create",title="Stale",selection="benchmark",experiment=raw)
        start=self.call("create",title="Example",selection="benchmark",demo=True)
        with self.assertRaises(ValueError):
            handle(self.db,"other",[],dict(op="open",id=start["id"]))

    def test_run_validation(self):
        tasks=self.call("tasks",selection="benchmark")
        arm=demo(tasks)["arms"][0]
        row=arm["runs"][0]
        for runs in ([],[row,row],[dict(row,prompt="different")],[dict(row,latency_ms=-2)],
                     [dict(row,cost_usd=float("nan"))],[dict(row,retrieved=["u1"])]):
            with self.assertRaises(ValueError):
                validate_arm(dict(arm,runs=runs),tasks)


class RunnerTest(unittest.TestCase):
    @patch("run_pair.urlopen")
    def test_prompt_isolation(self,mock):
        mock.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Response"}}'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"knowledge.json"
            path.write_text(json.dumps(fixtures()))
            trial=run(dict(cases=[dict(case_id="c1",prompt="Check congestion")]),["m","m"],["none",path])
        a,b=trial["arms"]
        self.assertFalse(a["runs"][0]["retrieved"])
        self.assertEqual(b["runs"][0]["retrieved"],["u1@1"])
        for call in mock.call_args_list:
            self.assertNotIn("Measure utilization",call.args[0].data.decode())
            self.assertEqual(json.loads(call.args[0].data)["messages"][-1]["content"],"Check congestion")
