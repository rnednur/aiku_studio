import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory

from benchmark import load_suite
from knowledge import build, counts, unit_item, validate_snapshot
from studio import catalog, connect, submit


def example(recipe):
    unit = dict(id="example", revision="1", title="Example", hypothesis="Possible loss",
                evidence=[dict(id="loss", description="Check loss", required=True,
                               condition={"metric": "loss_ratio"})],
                provenance=[dict(source_id="ref")], interventions=["Inspect counters"])
    manifest = dict(pack_id="sample", version="1", sources=[dict(id="ref", title="Sample")])
    routes = {"loss": {"recipe_id": recipe}} if recipe else {}
    return unit_item(manifest, unit, routes)


class KnowledgeTest(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(counts([example(None)]), (1, 1, 1, 0))
        self.assertEqual(counts([example("route")]), (1, 1, 1, 1))

    def test_version_and_review(self):
        item = example("route")
        changed = example("new-route")
        self.assertNotEqual(item["version"], changed["version"])
        con = connect(":memory:")
        self.addCleanup(con.close)
        data = dict(key=item["key"], version=item["version"], section=1, reviewer="SME",
                    verdict="Need evidence", rationale="No baseline", replacement="")
        submit(con, "demo", [item], data)
        with self.assertRaises(ValueError):
            submit(con, "demo", [changed], data)
        snapshot = json.loads(con.execute("SELECT snapshot FROM reviews").fetchone()[0])
        self.assertEqual(snapshot["sections"][1]["recipe"], "route")

    def test_index_precedence(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            index = directory / "knowledge.json"
            items = [example("route")]
            index.write_text(json.dumps(items))
            with patch("studio.CACHE", directory), patch("studio.INDEX", index):
                self.assertEqual(catalog(directory), items)

    def test_incomplete_import(self):
        with self.assertRaises(ValueError):
            validate_snapshot([{}] * 26, [example("route")])

    @unittest.skipUnless(os.getenv("AIKU_ROOT"), "Set AIKU_ROOT for full corpus test")
    def test_corpus(self):
        root = Path(os.environ["AIKU_ROOT"])
        cases = load_suite(root / "examples/evaluation")
        items = build(root)
        self.assertEqual(validate_snapshot(cases, items), (16, 914, 3671, 3671))
        voice = next(i for i in items if i["key"] == "ims.voice.media-one-way")
        self.assertIn("synthetic.voice_direction_gap", json.dumps(voice))
