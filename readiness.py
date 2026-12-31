"""Read-only maturity estimates from snapshot reviews and local evidence references."""
from collections import defaultdict
import json
import re

from workflow import field, normalized

SCOPE = ("vendor", "product", "release", "technology")
STAGES = ("data", "operations", "policy")


def initialize(con):
    con.execute("""CREATE TABLE IF NOT EXISTS validation_log (
        id INTEGER PRIMARY KEY, source TEXT, recipe TEXT, version TEXT, scope TEXT,
        gate TEXT, reference TEXT, reviewer TEXT, recorded TEXT DEFAULT CURRENT_TIMESTAMP)""")


def scope_key(scope):
    if not isinstance(scope, dict) or set(scope) != set(SCOPE):
        raise ValueError("Provide vendor, product, software release and technology.")
    return json.dumps({k: field(scope, k) for k in SCOPE}, sort_keys=True)


def required(unit):
    return {f"mapping/{i}": section for i, section in enumerate(unit["sections"])
            if section.get("required")}


def record(con, source, items, data):
    if not isinstance(data, dict):
        raise ValueError("Expected a validation record.")
    unit = next((i for i in items if i.get("revision") and i["key"] == data.get("key")
                 and i["version"] == data.get("version")), None)
    if not unit:
        raise ValueError("Unknown unit or outdated snapshot.")
    gate = field(data, "gate")
    if gate not in (*STAGES, *required(unit)):
        raise ValueError("Unknown validation step.")
    reference = "" if data.get("withdraw") is True else field(data, "reference", 160)
    if reference and not re.fullmatch(r"[A-Za-z0-9_./:@+-]+", reference):
        raise ValueError("Enter an opaque evidence identifier without spaces.")
    with con:
        con.execute("""INSERT INTO validation_log
            (source,recipe,version,scope,gate,reference,reviewer) VALUES (?,?,?,?,?,?,?)""",
            (source, unit["key"], unit["version"], scope_key(data.get("scope")), gate,
             reference, field(data, "reviewer")))


def summarize(unit, rows, log, unsafe):
    votes = defaultdict(lambda: defaultdict(set))
    for row in rows:
        votes[row["section"]][normalized(row["reviewer"])].add(row["verdict"])
    agreed = compared = accepted = 0
    disagreements = []
    for index, reviewers in votes.items():
        verdicts = set.union(*reviewers.values())
        accepted += verdicts == {"Accept"}
        if len(reviewers) >= 2:
            compared += 1
            if len(verdicts) == 1:
                agreed += 1
            else:
                disagreements.append(index)
    mappings = required(unit)
    latest = {event["gate"]: event for event in log}
    mapped = sum(bool(latest.get(k, {}).get("reference")) for k in mappings)
    linked = sum(bool(s.get("bound")) for s in mappings.values())
    sources = any(s["name"] == "Source references" and s["body"].strip() for s in unit["sections"])
    level = int(sources)
    gaps = []
    if not sources:
        gaps.append("Missing source references")
    if accepted < len(unit["sections"]):
        gaps.append("Sections awaiting acceptance")
    if unsafe:
        gaps.append("Unsafe trace or review")
    if not gaps:
        level = 2
    if not mappings or linked != len(mappings):
        gaps.append("Incomplete logical routes")
    if not mappings or mapped != len(mappings):
        gaps.append("Vendor mapping references missing")
    # A changed or withdrawn mapping invalidates older downstream attestations.
    last = max((event["id"] for k, event in latest.items() if k in mappings), default=0)
    for gate in STAGES:
        event = latest.get(gate)
        if not event or not event["reference"] or event["id"] <= last:
            gaps.append(f"Missing or stale {gate} reference")
        if event:
            last = max(last, event["id"])
        if not gaps:
            level += 1
    return dict(level=level, accepted=accepted, reviewed=len(votes), compared=compared,
                agreed=agreed, disagreements=disagreements, mapped=mapped, linked=linked,
                required=len(mappings), gaps=gaps, log=log, unsafe=unsafe)


def dashboard(con, source, items, scope=None):
    scopes = [r[0] for r in con.execute(
        "SELECT DISTINCT scope FROM validation_log WHERE source=? ORDER BY scope", (source,))]
    target = scope_key(scope) if scope is not None else None
    logs, reviews = defaultdict(list), defaultdict(list)
    for row in con.execute("""SELECT id,recipe,version,gate,reference,reviewer,recorded
            FROM validation_log WHERE source=? AND scope=? ORDER BY id""", (source, target)):
        logs[row["recipe"], row["version"]].append(dict(row))
    for row in con.execute("SELECT recipe,version,section,reviewer,verdict FROM reviews WHERE source=?", (source,)):
        reviews[row["recipe"], row["version"]].append(row)
    unsafe = {(r[0], r[1]) for r in con.execute(
        "SELECT recipe,version,payload FROM traces WHERE source=?", (source,))
        if json.loads(r[2])["outcome"] == "unsafe"}
    stats = {}
    for unit in items:
        if unit.get("revision"):
            key = unit["key"], unit["version"]
            blocked = key in unsafe or any(r["verdict"] == "Unsafe" for r in reviews[key])
            stats[unit["key"]] = summarize(unit, reviews[key], logs[key], blocked)
    return dict(scopes=[json.loads(s) for s in scopes], stats=stats)
