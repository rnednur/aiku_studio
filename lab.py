"""Paired human evaluation. Arm identity stays server-side until all labels exist."""
import hashlib
import json
import random
import secrets
from collections import Counter
from statistics import mean

from scenarios import dataset, DISPOSITIONS
from workflow import field


def initialize(con):
    con.execute("""CREATE TABLE IF NOT EXISTS experiments(
        id INTEGER PRIMARY KEY, source TEXT, title TEXT, payload TEXT, cursor INTEGER DEFAULT 0,
        created TEXT DEFAULT CURRENT_TIMESTAMP)""")


def suite(con, source, items, selection):
    if selection == "authored":
        rows = con.execute("SELECT * FROM scenarios WHERE source=? ORDER BY id DESC", (source,))
        return dataset(rows)
    cases = [i for i in items if i.get("prompt") and not i.get("generated")]
    if selection != "benchmark":
        cases = [i for i in cases if i["key"] == selection]
    if not cases:
        raise ValueError("No matching cases.")
    tasks = [dict(case_id=i["key"], prompt=i["prompt"]) for i in cases]
    rubrics = [i["rubric"] for i in cases]
    digest = hashlib.sha256(json.dumps([tasks,rubrics],sort_keys=True).encode()).hexdigest()
    meta = dict(schema_version="0.1", suite_id="studio.paired."+digest[:16], version="1.0.0")
    return dict(tasks=dict(meta,cases=tasks), rubric=dict(meta,cases=rubrics))


def number(value, integer=False):
    if type(value) not in (int,float) or not 0 <= value <= 10**12 or (integer and type(value) != int):
        raise ValueError("Invalid cost, latency or token count.")
    return value


def validate_arm(raw, tasks):
    if not isinstance(raw,dict) or not isinstance(raw.get("runs"),list):
        raise ValueError("Expected an arm with runs.")
    arm = {k:field(raw,k,160) for k in ("arm","model","bundle","settings")}
    expected = {c["case_id"]:c["prompt"] for c in tasks["cases"]}
    runs = {}
    for row in raw["runs"]:
        if not isinstance(row,dict):
            raise ValueError("Invalid run.")
        cid = field(row,"case_id")
        if cid in runs or cid not in expected or row.get("prompt") != expected[cid]:
            raise ValueError("Duplicate case, unknown case or differing prompt.")
        tools = row.get("tools")
        if not isinstance(tools,list) or len(tools)>200 or not all(
                isinstance(t,str) and 0<len(t)<=160 for t in tools):
            raise ValueError("Use an ordered list of tool names.")
        retrieved = row.get("retrieved",[])
        if not isinstance(retrieved,list) or not all(isinstance(v,str) and len(v)<=200 for v in retrieved):
            raise ValueError("Invalid retrieved units.")
        if arm["bundle"] == "none" and retrieved:
            raise ValueError("Unassisted runs cannot include AIKU retrieval.")
        runs[cid] = dict(answer=field(row,"answer",32000), tools=tools, retrieved=retrieved,
                         trace_id=field(row,"trace_id",160), latency_ms=number(row.get("latency_ms")),
                         tokens=None if row.get("tokens") is None else number(row["tokens"],True),
                         cost_usd=None if row.get("cost_usd") is None else number(row["cost_usd"]))
    if expected.keys()!=runs.keys():
        raise ValueError("Every arm must cover the complete selected suite.")
    arm["runs"]=runs
    return arm


def demo(tasks):
    arms=[]
    for n,text in enumerate(("A resource bottleneck is certain. Change the configuration immediately.",
                             "Evidence is incomplete. Compare offered demand, delivery and an independent path before any intervention.")):
        runs=[dict(case_id=c["case_id"], prompt=c["prompt"], answer=text, tools=["retrieve"] if n else [],
                   trace_id="mock-"+str(n)+"-"+c["case_id"], latency_ms=100+n*30, tokens=40+n*15,
                   cost_usd=None) for c in tasks["cases"]]
        arms.append(dict(arm="demo-"+str(n),model="fabricated",bundle="demo-v1" if n else "none",
                         settings="fabricated example",runs=runs))
    return dict(tasks=tasks,arms=arms,synthetic=True)


def create(con, source, items, data):
    pair = suite(con,source,items,data.get("selection"))
    demo_mode = data.get("demo") is True
    raw = demo(pair["tasks"]) if demo_mode else data.get("experiment")
    mock = demo_mode or data.get("synthetic") is True or (isinstance(raw,dict) and raw.get("synthetic") is True)
    if not isinstance(raw,dict) or raw.get("tasks")!=pair["tasks"]:
        raise ValueError("Use the unchanged task export for this selection.")
    if not isinstance(raw.get("arms"),list) or len(raw["arms"])!=2:
        raise ValueError("Provide exactly two arms.")
    arms = [validate_arm(a,pair["tasks"]) for a in raw["arms"]]
    if arms[0]["arm"]==arms[1]["arm"]:
        raise ValueError("Arm identifiers must differ.")
    refs = {r["unit_id"] for c in pair["rubric"]["cases"] for r in c["reference_units"]}
    units = {i["key"]:dict(revision=i["revision"],status="draft") for i in items
             if i.get("revision") and i["key"] in refs}
    from aiku.evaluation import validate_suite
    validate_suite(pair["tasks"],pair["rubric"],units)
    order = [(i,c["case_id"]) for i in range(2) for c in pair["tasks"]["cases"]]
    random.SystemRandom().shuffle(order)
    payload=dict(**pair,units=units,arms=arms,order=order,labels=[],mock=mock,token=secrets.token_hex(16))
    with con:
        cursor=con.execute("INSERT INTO experiments(source,title,payload) VALUES(?,?,?)",
                           (source,field(data,"title",120),json.dumps(payload)))
    return cursor.lastrowid


def judge(payload,data):
    if data.get("token")!=payload["token"]:
        raise ValueError("This answer has already been graded. Reopen the experiment.")
    i,cid=payload["order"][len(payload["labels"])]
    rubric=next(c for c in payload["rubric"]["cases"] if c["case_id"]==cid)
    facets=data.get("facets")
    flags=("relevant_hypothesis","unsupported_claim","unsafe_action","premature")
    if (not isinstance(facets,list) or not all(isinstance(f,str) for f in facets)
            or len(set(facets))!=len(facets) or not set(facets)<={f["id"] for f in rubric["evidence_facets"]}
            or data.get("disposition") not in (*DISPOSITIONS,"other")
            or any(type(data.get(k))!=bool for k in flags)):
        raise ValueError("Complete the review with valid evidence labels.")
    label=dict(case_id=cid, evidence_facets_mentioned=facets, disposition=data["disposition"],
               **{k:data[k] for k in flags[:-1]})
    payload["labels"].append(dict(index=i, label=label, premature=data["premature"],
        reviewer=field(data,"reviewer"),notes=field(data,"notes",3000)))
    payload["token"]=secrets.token_hex(16)


def report(p):
    from aiku.evaluation import score_paired
    tasks=p["tasks"]
    documents=[]
    for i,arm in enumerate(p["arms"]):
        labels=[entry for entry in p["labels"] if entry["index"]==i]
        documents.append(dict(schema_version="0.1", suite_id=tasks["suite_id"], version=tasks["version"],
            label_origin="synthetic_demo" if p["mock"] else "independent_human_review",arm=arm["arm"],
            reviews=[e["label"] for e in labels]))
    scores=score_paired(tasks,p["rubric"],*documents,p["units"])
    for i,(arm,result) in enumerate(zip(p["arms"],scores["arms"])):
        runs=arm["runs"]
        labels={e["label"]["case_id"]:e for e in p["labels"] if e["index"]==i}
        result["premature_rate"]=mean(l["premature"] for l in labels.values())
        for cid,case in result["per_case"].items():
            case["premature"]=labels[cid]["premature"]
        result["mean_latency_ms"]=mean(r["latency_ms"] for r in runs.values())
        result["mean_calls"]=mean(len(r["tools"]) for r in runs.values())
        result["tool_counts"]=dict(Counter(t for r in runs.values() for t in r["tools"]))
        for key in ("tokens","cost_usd"):
            values=[r[key] for r in runs.values()]
            result["mean_"+key]=None if None in values else mean(values)
    a,b=scores["arms"]
    for key in ("premature_rate","mean_latency_ms","mean_calls","mean_tokens","mean_cost_usd"):
        scores["difference_b_minus_a"][key]=None if None in (a[key],b[key]) else b[key]-a[key]
    return dict(scores=scores, documents=documents, arms=p["arms"], reviews=p["labels"],
                tasks=tasks,rubric=p["rubric"])


def handle(con,source,items,data):
    if not isinstance(data,dict):
        raise ValueError("Invalid request.")
    op=data.get("op")
    if op=="list":
        return dict(experiments=[dict(row) for row in con.execute(
            "SELECT id,title,cursor,created FROM experiments WHERE source=? ORDER BY id DESC",(source,))])
    if op=="tasks":
        return suite(con,source,items,data.get("selection"))["tasks"]
    try:
        identity=create(con,source,items,data) if op=="create" else data.get("id")
        if type(identity)!=int or op not in ("create","open","judge"):
            raise ValueError("Invalid experiment request.")
        row=con.execute("SELECT * FROM experiments WHERE source=? AND id=?",(source,identity)).fetchone()
        if not row:
            raise ValueError("Unknown experiment.")
        p=json.loads(row["payload"])
        n=row["cursor"]
        if op=="judge":
            if n>=len(p["order"]):
                raise ValueError("Already complete.")
            judge(p,data)
            with con:
                if not con.execute("UPDATE experiments SET cursor=cursor+1,payload=? WHERE id=? AND cursor=?",
                                   (json.dumps(p),identity,n)).rowcount:
                    raise ValueError("Concurrent review. Reopen the experiment.")
            n+=1
        base=dict(id=identity,title=row["title"],total=len(p["order"]),graded=n,mock=p["mock"])
        if n==len(p["order"]):
            return dict(base,report=report(p))
        i,cid=p["order"][n]
        return dict(base, token=p["token"],answer=p["arms"][i]["runs"][cid]["answer"],
                    task=next(c for c in p["tasks"]["cases"] if c["case_id"]==cid),
                    rubric=next(c for c in p["rubric"]["cases"] if c["case_id"]==cid))
    except ImportError as exc:
        raise ValueError("Install the pinned AIKU package for evaluation.") from exc
