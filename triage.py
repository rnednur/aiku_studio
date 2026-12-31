"""Explainable, snapshot-scoped review triage. No execution privileges."""
from collections import Counter, defaultdict
from difflib import unified_diff
import json
import re

from workflow import field, normalized


def initialize(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS expertise (
            source TEXT, identity TEXT, name TEXT, domain TEXT,
            PRIMARY KEY(source, identity, domain));
        CREATE TABLE IF NOT EXISTS traces (
            source TEXT, trace_id TEXT, recipe TEXT, version TEXT, payload TEXT,
            PRIMARY KEY(source, trace_id, recipe, version));
        CREATE TABLE IF NOT EXISTS review_trace (
            review_id INTEGER PRIMARY KEY, trace_id TEXT);
    """)


def import_trace(con, source, items, trace):
    fields = {"trace_id", "bundle_id", "bundle_version", "key", "version", "outcome", "tools"}
    if not isinstance(trace, dict) or set(trace) != fields:
        raise ValueError("Use the trace template exactly. Omit raw queries and payloads.")
    identifiers = [trace[k] for k in fields - {"tools"}]
    tools = trace["tools"]
    if not isinstance(tools, list) or len(tools) > 50 or not all(
            isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_./:@+-]{1,180}", v)
            for v in identifiers + tools):
        raise ValueError("Use identifiers only and up to 50 tool names.")
    if trace["outcome"] not in ("ok", "failed", "abstained", "unsafe"):
        raise ValueError("Choose ok, failed, abstained or unsafe.")
    if not any(i["key"] == trace["key"] and i["version"] == trace["version"] for i in items):
        raise ValueError("Unknown item or stale trace version.")
    con.execute("INSERT INTO traces VALUES(?,?,?,?,?)",
                (source, trace["trace_id"], trace["key"], trace["version"], json.dumps(trace)))


def update(con, source, items, data, path):
    if not isinstance(data, dict):
        raise ValueError("Invalid request.")
    with con:
        if path == "/api/trace":
            return import_trace(con, source, items, data.get("trace"))
        name = field(data, "reviewer")
        domain = field(data, "domain", 200)
        if not any(i["domain"] == domain for i in items):
            raise ValueError("Unknown domain.")
        if data.get("remove") is True:
            con.execute("DELETE FROM expertise WHERE source=? AND identity=? AND domain=?",
                        (source, normalized(name), domain))
        else:
            con.execute("INSERT OR REPLACE INTO expertise VALUES(?,?,?,?)",
                        (source, normalized(name), name, domain))


def conflicts(items):
    """Opposing equality tests on a shared metric within one pack are candidates only."""
    groups = defaultdict(lambda: defaultdict(set))
    for unit in items:
        if not unit.get("revision"):
            continue
        for section in unit["sections"]:
            if not section.get("required") or not section.get("metric"):
                continue
            # Existing v0.2 snapshots preserve the condition in the rendered evidence block.
            condition = section["body"].split("\n\n")
            if len(condition) < 2:
                continue
            fields = dict(line.split(": ", 1) for line in condition[1].splitlines() if ": " in line)
            if fields.get("Op") != "eq" or not fields.get("Unit"):
                continue
            try:
                value = float(fields["Value"])
            except (ValueError, KeyError):
                continue
            groups[unit["domain"], section["metric"], fields["Unit"]][value].add(unit["key"])
    result = defaultdict(list)
    for (_, metric, measure), values in groups.items():
        if len(values) < 2:
            continue
        for value, ids in values.items():
            for key in ids:
                for other, peers in values.items():
                    if other != value and peers - {key}:
                        result[key].append(dict(metric=metric, unit=measure, value=value,
                                                other=other, peers=sorted(peers - {key})))
    return result


def analyze(con, source, items, reviews, assignments):
    current = {i["key"]: i for i in items}
    profiles = defaultdict(list)
    for row in con.execute("SELECT * FROM expertise WHERE source=?", (source,)):
        profiles[row["domain"]].append(row["name"])
    traces = defaultdict(list)
    links = {}
    for row in con.execute("SELECT * FROM traces WHERE source=?", (source,)):
        trace = json.loads(row["payload"])
        links[row["recipe"], row["version"], row["trace_id"]] = trace
        if current.get(row["recipe"], {}).get("version") == row["version"]:
            traces[row["recipe"]].append(trace)
    active = defaultdict(list)
    completed = defaultdict(set)
    for r in reviews:
        key = r["recipe"]
        r["trace"] = links.get((key, r["version"], r.get("trace_id")))
        if r["replacement"]:
            prior = r["snapshot"]["sections"][r["section"]]["body"]
            r["diff"] = "\n".join(unified_diff(prior.splitlines(), r["replacement"].splitlines(),
                                               "reviewed", "proposed", lineterm=""))
        if current.get(key, {}).get("version") == r["version"]:
            active[key].append(r)
            completed[key, normalized(r["reviewer"])].add(r["section"])
    load = Counter()
    for a in assignments:
        item = current.get(a["recipe"])
        name = normalized(a["assignee"])
        if item and item["version"] == a["version"] and len(completed[item["key"], name]) < len(item["sections"]):
            load[name] += 1
    flags = conflicts(items)
    result = {}
    for item in items:
        key = item["key"]
        reasons = {}
        rows = active[key]
        outcomes = {t["outcome"] for t in traces[key]}
        if "unsafe" in outcomes or any(r["verdict"] == "Unsafe" for r in rows):
            reasons["Safety concern"] = 100
        if "failed" in outcomes:
            reasons["Failed trace"] = 35
        if "abstained" in outcomes or any(r["verdict"] == "Need evidence" for r in rows):
            reasons["Evidence requested"] = 15
        if flags[key]:
            reasons["Possible metric conflict"] = 25
        if any(s.get("required") and not s.get("bound") for s in item["sections"]):
            reasons["Unlinked evidence"] = 20
        if any(r["replacement"] and not r["outcome"] for r in rows):
            reasons["Proposal pending"] = 10
        if not rows:
            reasons["Unreviewed"] = 5
        names = profiles.get(item["domain"], [])
        eligible = [n for n in names if len(completed[key, normalized(n)]) < len(item["sections"])]
        candidate = min(eligible, key=lambda n: (load[normalized(n)], normalized(n)), default=None)
        result[key] = dict(score=sum(reasons.values()), reasons=reasons, conflicts=flags[key],
                           suggested=candidate, load=load[normalized(candidate)] if candidate else 0,
                           traces=traces[key])
    return dict(triage=result, profiles=profiles)
