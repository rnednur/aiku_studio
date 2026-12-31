"""Read AIKU's paired evaluation suite without modifying the source repository."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

PIN = "9e5c4200484ce76d4934e7aa9187d26993ab01bb"
CACHE = Path(__file__).resolve().parent / "private" / "evaluation"
HASHES = {
    "tasks": "6e3638eee1f058d11f29d08e9070304a4852bcdaa047e387d51b214fd1a074a1",
    "rubric": "6e21f109be293f86fbb2f373f04a5cdd3f7d369093cafd4d102eee476d2a07c5",
}
# Short navigation labels for v0.3.0 only. All prompts and criteria come from AIKU.
LABELS = """RAN|Downlink throughput under load
RAN|Weak uplink performance
RAN|Gaps in walk-test coverage
RAN|Cell footprint and PCI reuse
RAN|Late handover on a road
RAN|Unused second-band capacity
RAN|Service after alarm clearance
RAN|Downlink HARQ failures
RAN|Low secondary-cell delivery
Voice|One-way audio
Transport|Application latency
Transport|Service loss localization
FWA|Wi-Fi client throughput
RAN|RF prediction mismatch
Assurance|Service failure attribution
Assurance|Post-change degradation
Assurance|Outage forecast evaluation
Assurance|Incident exposure
Assurance|Duplicate alarm records
Business|Revenue impact of a KPI
Energy|Site energy accounting
Energy|Active user aggregation
Energy|Cluster energy savings
Investigation|Case prioritization
Investigation|Competing hypotheses
Investigation|Learning from closed cases""".splitlines()


def load_suite(directory):
    tasks, rubric = [json.loads((directory / f"{name}.json").read_text(encoding="utf-8"))
                     for name in HASHES]
    if any(tasks[k] != rubric[k] for k in ("suite_id", "version", "schema_version")):
        raise ValueError("Suite metadata mismatch")
    refs = {r["case_id"]: r for r in rubric["cases"]}
    ids = {t["case_id"] for t in tasks["cases"]}
    if not ids or ids != refs.keys() or len(ids) != len(tasks["cases"]) or len(ids) != len(rubric["cases"]):
        raise ValueError("Missing or duplicate case IDs")
    labels = {f"BENCH-{i:02}": label.split("|") for i, label in enumerate(LABELS, 1)}
    items = []
    for task in tasks["cases"]:
        key = task["case_id"]
        ref = refs[key]
        domain, title = ("Evaluation", key)
        if tasks["suite_id"] == "synthetic.telecom.evaluation" and tasks["version"] == "0.3.0":
            domain, title = labels.get(key, (domain, title))
        payload = [tasks["suite_id"], tasks["version"], task, ref]
        version = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        items.append(dict(key=key, title=title, domain=domain, version=version,
                          suite=tasks["version"], prompt=task["prompt"], rubric=ref,
                          sections=[dict(name="Decision rubric", body=ref["decision_rubric"])]))
    return items


if __name__ == "__main__":
    files = {}
    for name, digest in HASHES.items():
        url = f"https://raw.githubusercontent.com/rnednur/aiku/{PIN}/examples/evaluation/{name}.json"
        with urlopen(url, timeout=20) as response:
            raw = response.read().rstrip() + b"\n"
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Unexpected {name} checksum")
        files[name] = raw
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, raw in files.items():
        (CACHE / f"{name}.json").write_bytes(raw)
    print(f"Ready to review {len(load_suite(CACHE))} AIKU cases")
