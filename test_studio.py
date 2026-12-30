import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from benchmark import CACHE, load_suite
from studio import server


class StudioTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.recipe = self.root / "test.md"
        self.recipe.write_text("# Test\n## Decision\nWait")
        app = server(self.root, self.root / "db", 0)
        threading.Thread(target=app.serve_forever, daemon=True).start()
        self.addCleanup(app.server_close)
        self.addCleanup(app.shutdown)
        self.app = app
        self.url = f"http://127.0.0.1:{app.server_port}"
        self.review = dict(key="test.md", version=self.state()["items"][0]["version"],
                           section=0, reviewer="Reviewer", verdict="Revise",
                           rationale="More detail", replacement="Wait for evidence")

    def state(self):
        with urlopen(self.url + "/api/studio") as response:
            return json.load(response)

    def post(self, status, **changes):
        body = json.dumps({**self.review, **changes}).encode()
        request = Request(self.url + "/api/reviews", body, {"Content-Type": "application/json"})
        try:
            with urlopen(request) as response:
                self.assertEqual(response.status, status)
        except HTTPError as exc:
            self.assertEqual(exc.code, status)

    def test_history_and_stale_reviews(self):
        self.post(201)
        self.post(409)
        self.assertEqual(self.recipe.read_text(), "# Test\n## Decision\nWait")
        self.recipe.write_text("# Changed")
        self.post(400, reviewer="Another")
        self.assertEqual(self.state()["reviews"][0]["snapshot"]["title"], "Test")

    def test_invalid(self):
        self.post(400, section=-1)
        self.post(400, replacement="")
        self.post(400, reviewer="")
        self.assertFalse(self.state()["reviews"])

    def test_mismatch(self):
        for name in ["tasks", "rubric"]:
            (self.root / (name + ".json")).write_text(json.dumps(dict(
                suite_id="example", version="1", schema_version="1", cases=[dict(case_id=name)])))
        with self.assertRaises(ValueError):
            load_suite(self.root)

    @unittest.skipUnless((CACHE / "tasks.json").exists(), "Run python benchmark.py")
    def test_upstream(self):
        items = load_suite(CACHE)
        self.app.directory = CACHE
        self.assertEqual(len(self.state()["items"]), 26)
        for asset in ["/", "/studio.js", "/style.css"]:
            with urlopen(self.url + asset) as response:
                self.assertTrue(response.read())
        first = dict(key=items[0]["key"], version=items[0]["version"])
        self.post(400, **first)
        self.post(201, assessment="Check load", **first)
        record = self.state()["reviews"][0]
        self.assertEqual(record["assessment"], "Check load")
        self.assertEqual(record["snapshot"], items[0])
        self.assertTrue(all(i["rubric"]["case_id"] == i["key"] for i in items))
