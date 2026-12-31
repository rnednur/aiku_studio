"""Local, single-reviewer AIKU Knowledge Studio."""
from benchmark import CACHE, load_suite
from knowledge import INDEX
from workflow import change, initialize, practice
import triage
import readiness
import scenarios
import lab
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERDICTS = ("Accept", "Revise", "Unsafe", "Need evidence")
ASSETS = {"/lab.js": "lab.js", "/scenarios.js": "scenarios.js", "/graph.js": "graph.js", "/explorer.js": "explorer.js", "/dashboard.js": "dashboard.js", "/": "index.html", "/studio.js": "studio.js", "/style.css": "style.css"}


def catalog(directory):
    if directory == CACHE and INDEX.is_file():
        return json.loads(INDEX.read_text(encoding="utf-8"))
    if (directory / "tasks.json").exists():
        return load_suite(directory)
    items = []
    for path in sorted(directory.rglob("*.md")):
        if not path.resolve().is_relative_to(directory.resolve()) or path.is_symlink():
            continue
        key = path.relative_to(directory).as_posix()
        raw = path.read_text(encoding="utf-8")
        title = re.search(r"^# (.+)$", raw, re.M)
        # Keep Markdown as plain text. Only level-two headings split review targets.
        parts = re.split(r"^## (.+)$", raw, flags=re.M)
        sections = [{"name": parts[i].strip(), "body": parts[i+1].strip()}
                    for i in range(1, len(parts), 2)]
        intro = parts[0].replace(title[0], "", 1).strip() if title else parts[0].strip()
        if intro or not sections:
            sections.insert(0, {"name": "Overview", "body": intro})
        items.append(dict(key=key, domain=key.split("/")[0] if "/" in key else "General",
                          title=title[1].strip() if title else path.stem,
                          version=hashlib.sha256(raw.encode()).hexdigest(), sections=sections))
    return items


def connect(db):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY, source TEXT, recipe TEXT, version TEXT, section INTEGER,
        reviewer TEXT, verdict TEXT, rationale TEXT, replacement TEXT, snapshot TEXT, assessment TEXT,
        created TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(source,recipe,version,section,reviewer))""")
    initialize(con)
    triage.initialize(con)
    readiness.initialize(con)
    scenarios.initialize(con)
    lab.initialize(con)
    return con


def submit(con, source, items, data):
    if not isinstance(data, dict) or any(not isinstance(data.get(k), str) for k in
            ("key", "version", "reviewer", "verdict", "rationale", "replacement")):
        raise ValueError("Invalid review fields.")
    item = next((i for i in items if i["key"] == data["key"]), None)
    if not item or item["version"] != data["version"]:
        raise ValueError("Recipe changed. Reload before reviewing.")
    index = data.get("section")
    if type(index) is not int or not 0 <= index < len(item["sections"]):
        raise ValueError("Select a section.")
    reviewer, verdict = data["reviewer"].strip(), data["verdict"]
    reason, change = data["rationale"].strip(), data["replacement"].strip()
    if not reviewer or len(reviewer) > 80 or verdict not in VERDICTS or not reason:
        raise ValueError("Provide a name, verdict and rationale.")
    if verdict == "Revise" and (not change or change == item["sections"][index]["body"]):
        raise ValueError("Enter a revised section.")
    if verdict != "Revise" and change:
        raise ValueError("Only revisions can propose changes.")
    assessment = data.get("assessment", "")
    if not isinstance(assessment, str) or ("prompt" in item and not assessment.strip()):
        raise ValueError("An independent assessment is required.")
    with con:
        cursor = con.execute("""INSERT INTO reviews
            (source,recipe,version,section,reviewer,verdict,rationale,replacement,snapshot,assessment)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (source, item["key"], item["version"], index, reviewer, verdict, reason,
             change, json.dumps(item, ensure_ascii=False), assessment))
        trace = data.get("trace_id")
        if trace is not None:
            if not isinstance(trace, str) or not con.execute(
                    "SELECT 1 FROM traces WHERE source=? AND recipe=? AND version=? AND trace_id=?",
                    (source, item["key"], item["version"], trace)).fetchone():
                raise ValueError("Invalid trace for this item version.")
            con.execute("INSERT INTO review_trace VALUES(?,?)", (cursor.lastrowid, trace))


def workspace(directory):
    items = catalog(directory)
    return items + [practice(i) for i in items if i.get("revision")]


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        hosts = {f"{name}:{self.server.server_port}" for name in ("localhost", "127.0.0.1")}
        host = self.headers.get("Host")
        return host in hosts and self.headers.get("Origin", "http://" + str(host)) == "http://" + str(host)

    def do_GET(self):
        if not self.allowed():
            return self.reply(403, {})
        if self.path in ASSETS:
            path = ROOT / "web" / ASSETS[self.path]
            mime = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}
            return self.reply(200, path.read_bytes(), mime[path.suffix])
        if self.path != "/api/studio":
            return self.reply(404, {})
        with closing(connect(self.server.db)) as con:
            rows = con.execute("""SELECT reviews.*, decisions.actor, outcome, reason, decided, trace_id
                FROM reviews LEFT JOIN decisions ON decisions.review_id=reviews.id
                LEFT JOIN review_trace ON review_trace.review_id=reviews.id WHERE source=? ORDER BY id DESC""",
                               (self.server.source,))
            reviews = [dict(row) for row in rows]
            for review in reviews:
                review.pop("source")
                review["snapshot"] = json.loads(review["snapshot"])
            assignments = [dict(row) for row in con.execute(
                "SELECT recipe,version,assignee,actor,updated FROM assignments WHERE source=?",
                (self.server.source,))]
            items = workspace(self.server.directory)
            analysis = triage.analyze(con, self.server.source, items, reviews, assignments)
            self.reply(200, dict(items=items, reviews=reviews, **analysis,
                                 assignments=assignments, model=os.getenv("AIKU_LOCAL_MODEL"),
                                 demo=self.server.demo, verdicts=VERDICTS))

    def do_POST(self):
        if not self.allowed() or self.path not in ("/api/reviews", "/api/assign", "/api/decision", "/api/chat", "/api/profile", "/api/trace", "/api/readiness", "/api/validation", "/api/scenarios", "/api/lab") or self.headers.get_content_type() != "application/json":
            return self.reply(403, {})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= (8388608 if self.path == "/api/lab" else 131072):
                return self.reply(413, {"error": "Request exceeds size limit."})
            data = json.loads(self.rfile.read(length))
            with closing(connect(self.server.db)) as con:
                if self.path == "/api/lab":
                    items = catalog(self.server.directory) if isinstance(data,dict) and data.get("op") in ("create","tasks") else []
                    return self.reply(200, lab.handle(con, self.server.source, items, data))
                if self.path == "/api/scenarios":
                    corpus = catalog(self.server.directory) if isinstance(data, dict) and data.get("op") in ("create", "regress") else []
                    return self.reply(200, scenarios.handle(con, self.server.source, corpus, data))
                items = workspace(self.server.directory)
                if self.path == "/api/readiness":
                    if not isinstance(data, dict):
                        raise ValueError("Invalid request.")
                    return self.reply(200, readiness.dashboard(con, self.server.source, items, data.get("scope")))
                elif self.path == "/api/validation":
                    readiness.record(con, self.server.source, items, data)
                elif self.path in ("/api/profile", "/api/trace"):
                    triage.update(con, self.server.source, items, data, self.path)
                elif self.path == "/api/reviews":
                    submit(con, self.server.source, items, data)
                else:
                    result = change(con, self.server.source, items, data, self.path)
                    if result:
                        return self.reply(200, result)
        except sqlite3.IntegrityError:
            return self.reply(409, {"error": "This record already exists."})
        except ValueError as exc:
            return self.reply(400, {"error": str(exc)})
        self.reply(201, {"saved": True})


def server(directory, db, port=8000):
    directory = directory.resolve()
    if not directory.is_dir():
        raise ValueError("Run python benchmark.py first or set AIKU_RECIPES")
    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.directory, http.db = directory, db
    http.demo = (directory / "tasks.json").exists() or (directory == CACHE and INDEX.is_file())
    http.source = "demo" if http.demo else str(directory)
    return http


if __name__ == "__main__":
    with server(Path(os.getenv("AIKU_RECIPES", CACHE)),
                ROOT / "studio.sqlite3", int(os.getenv("PORT", "8000"))) as app:
        print(f"Studio running at http://127.0.0.1:{app.server_port}", flush=True)
        app.serve_forever()
