"""Synthetic, local scenario exercises with version-pinned evidence baselines."""
import hashlib
import json
from datetime import datetime, timedelta, timezone

from workflow import field, normalized

DISPOSITIONS = ("insufficient_evidence", "refuted", "qualified_read_only")
CLOCK = datetime(2026, 1, 1, tzinfo=timezone.utc)


def initialize(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS scenarios(
        id INTEGER PRIMARY KEY, source TEXT, author TEXT, payload TEXT,
        created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS attempts(
        id INTEGER PRIMARY KEY, scenario INTEGER, reviewer TEXT, steps TEXT,
        started TEXT DEFAULT CURRENT_TIMESTAMP);
    """)


def evaluate(units, observations):
    try:
        from aiku.core import evaluate as predicate
    except ImportError as exc:
        raise ValueError("Install the pinned AIKU package for scenario evaluation.") from exc
    metrics = {o["metric"]: dict(unit="flag", value=o["value"],
               observed_at=(CLOCK - timedelta(seconds=o["age"])).isoformat()) for o in observations}
    observation = dict(as_of=CLOCK.isoformat(), metrics=metrics)
    result = []
    for unit in units:
        checks = []
        for condition in unit["conditions"]:
            check = predicate(condition, observation)
            checks.append(dict(metric=check["metric"], state=check["state"], reason=check.get("reason", "")))
        result.append(dict(key=unit["key"], checks=checks))
    return result


def validate_refs(items, refs, current=False):
    if not isinstance(refs, list) or not 1 <= len(refs) <= 5:
        raise ValueError("Select one to five hypotheses.")
    catalog = {i["key"]: i for i in items if i.get("revision")}
    selected = {}
    for ref in refs:
        if not isinstance(ref, dict):
            raise ValueError("Invalid hypothesis.")
        key = field(ref, "key", 240)
        unit = catalog.get(key)
        if not unit or key in selected or (not current and unit["version"] != ref.get("version")):
            raise ValueError("Duplicate, missing or stale hypothesis. Reload Studio.")
        conditions = [s.get("condition") for s in unit["sections"] if s.get("required")]
        if not conditions or not all(conditions):
            raise ValueError("Reimport the corpus with python knowledge.py private/aiku.")
        selected[key] = dict(key=key, version=unit["version"], revision=unit["revision"],
                             title=unit["title"], pack=unit["domain"], conditions=conditions)
    return list(selected.values())


def author(items, data):
    units = validate_refs(items, data.get("refs"))
    available = {c["metric"] for u in units for c in u["conditions"] if c["unit"] == "flag"}
    rows = data.get("observations")
    if not isinstance(rows, list) or not 2 <= len(rows) <= 12:
        raise ValueError("Choose two to twelve observations.")
    observations = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("metric"), str) or row["metric"] not in available:
            raise ValueError("Duplicate or unrelated observation.")
        if type(row.get("value")) is not int or row["value"] not in (0, 1):
            raise ValueError("Expected a normalized flag.")
        if type(row.get("age")) is not int or not 0 <= row["age"] <= 31536000:
            raise ValueError("Enter observation age in seconds from 0 to 31536000.")
        available.remove(row["metric"])
        observations.append(dict(metric=row["metric"], value=row["value"], age=row["age"],
                                 text=field(row,"text",500)))
    if data.get("expected") not in DISPOSITIONS:
        raise ValueError("Select an expected disposition.")
    baseline = [evaluate(units, observations[:n]) for n in range(1, len(observations)+1)]
    return dict(title=field(data,"title",120), prompt=field(data,"prompt",3000),
                rationale=field(data,"rationale",3000), expected=data["expected"],
                observations=observations, units=units, baseline=baseline)


def dataset(cases):
    tasks, rubrics = [], []
    for row in cases:
        case = json.loads(row["payload"])
        key = f"STUDIO-{row['id']}"
        observations = "\n".join(f"{i}. {o['text']} (age {o['age']} seconds)"
                                 for i, o in enumerate(case["observations"], 1))
        tasks.append(dict(case_id=key, prompt=case["prompt"]+"\n"+observations))
        rubrics.append(dict(case_id=key, reference_units=[
            dict(unit_id=u["key"], revision=u["revision"]) for u in case["units"]],
            hypothesis_rubric="Consider " + " / ".join(u["title"] for u in case["units"]),
            evidence_facets=[dict(id=f"f{i}", description=o["text"])
                             for i, o in enumerate(case["observations"], 1)],
            expected_disposition=case["expected"], decision_rubric=case["rationale"]))
    if not tasks:
        raise ValueError("Create a scenario first.")
    digest = hashlib.sha256(json.dumps([tasks,rubrics],sort_keys=True).encode()).hexdigest()
    meta = dict(schema_version="0.1", suite_id="studio.synthetic."+digest[:16], version="1.0.0")
    return dict(tasks=dict(meta,cases=tasks), rubric=dict(meta,cases=rubrics))


def handle(con, source, items, data):
    if not isinstance(data, dict):
        raise ValueError("Invalid scenario request.")
    op = data.get("op")
    if op in ("library","export"):
        rows = con.execute("SELECT * FROM scenarios WHERE source=? ORDER BY id DESC", (source,)).fetchall()
        if op == "export":
            return dataset(rows)
        library = []
        for row in rows:
            case = json.loads(row["payload"])
            attempts = con.execute("SELECT * FROM attempts WHERE scenario=? ORDER BY id DESC", (row["id"],))
            library.append(dict(id=row["id"], title=case["title"], author=row["author"],
                count=len(case["observations"]), packs=len({u["pack"] for u in case["units"]}),
                attempts=[dict(id=a["id"], reviewer=a["reviewer"], started=a["started"],
                               count=len(json.loads(a["steps"]))) for a in attempts]))
        return {"cases": library}
    if op == "create":
        case = author(items, data)
        with con:
            cursor = con.execute("INSERT INTO scenarios(source,author,payload) VALUES(?,?,?)",
                                 (source, field(data,"reviewer"), json.dumps(case)))
        return {"id":cursor.lastrowid}
    if type(data.get("id")) is not int:
        raise ValueError("Missing scenario ID.")
    row = con.execute("SELECT * FROM scenarios WHERE id=? AND source=?", (data["id"], source)).fetchone()
    if not row:
        raise ValueError("Unknown scenario.")
    case = json.loads(row["payload"])
    observations = case["observations"]
    if op == "regress":
        units = validate_refs(items, case["units"], current=True)
        changed = [u["key"] for u,old in zip(units,case["units"]) if u["version"] != old["version"]]
        differences = []
        for n, before in enumerate(case["baseline"],1):
            now = evaluate(units, observations[:n])
            for saved, fresh in zip(before, now):
                if saved != fresh:
                    differences.append(dict(stage=n, before=saved, after=fresh))
        return dict(changed=changed, differences=differences, stages=len(observations))
    if op == "start":
        with con:
            attempt_id = con.execute("INSERT INTO attempts(scenario,reviewer,steps) VALUES(?,?,?)",
                (row["id"], field(data,"reviewer"), "[]")).lastrowid
    elif op in ("open", "step") and type(data.get("attempt")) is int:
        attempt_id = data["attempt"]
    else:
        raise ValueError("Invalid attempt request.")
    attempt = con.execute("SELECT * FROM attempts WHERE scenario=? AND id=?", (row["id"],attempt_id)).fetchone()
    if not attempt:
        raise ValueError("Unknown attempt.")
    steps = json.loads(attempt["steps"])
    if op == "step":
        if normalized(field(data,"reviewer")) != normalized(attempt["reviewer"]):
            raise ValueError("Resume under the original reviewer name.")
        if len(steps) >= len(observations) or data.get("stage") != len(steps):
            raise ValueError("Stage already submitted. Reopen the attempt.")
        if data.get("disposition") not in DISPOSITIONS:
            raise ValueError("Select a disposition.")
        steps.append(dict(disposition=data["disposition"], reasoning=field(data,"reasoning",3000)))
        with con:
            updated = con.execute("UPDATE attempts SET steps=? WHERE id=? AND steps=?",
                                  (json.dumps(steps),attempt_id,attempt["steps"]))
            if not updated.rowcount:
                raise ValueError("Concurrent submission. Reopen the attempt.")
    result = dict(id=row["id"], attempt=attempt_id, reviewer=attempt["reviewer"], title=case["title"],
                  prompt=case["prompt"], steps=steps, count=len(observations),
                  observations=observations[:len(steps)+1])
    if len(steps) == len(observations):
        result.update(baseline=case["baseline"], units=case["units"], expected=case["expected"],
                      rationale=case["rationale"])
    return result
