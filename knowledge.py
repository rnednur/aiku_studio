"""Build a local, read-only review snapshot using AIKU's own validation APIs."""
import argparse
import hashlib
import json
from pathlib import Path

from benchmark import CACHE, load_suite

INDEX = CACHE / "knowledge.json"


def describe(value):
    if isinstance(value, dict):
        return "\n".join(f"{k.replace('_', ' ').capitalize()}: {describe(v)}"
                         for k, v in value.items())
    if isinstance(value, list):
        return "\n".join("• " + describe(v) for v in value)
    return str(value)


def unit_item(manifest, unit, routes):
    sections = []
    notes = unit.get("research_notes", {})
    sections.append(dict(name="Hypothesis", body=unit["hypothesis"] + "\n\n" +
                         describe({k: v for k, v in notes.items() if k != "mechanism"})))
    for ev in unit["evidence"]:
        route = routes.get(ev["id"])
        body = ev["description"] + "\n\n" + describe(ev["condition"])
        if route:
            body += "\n\nSynthetic route\n" + describe(route)
        else:
            body += "\n\nNo pinned route in this snapshot."
        sections.append(dict(name="Evidence · " + ev["id"], body=body,
                             metric=ev["condition"]["metric"], required=ev["required"],
                             bound=bool(route), recipe=route["recipe_id"] if route else ""))
    sections.append(dict(name="Investigation and validation", body=describe(unit["interventions"])))
    sources = {s["id"]: s for s in manifest["sources"]}
    refs = [dict(p, reference=sources[p["source_id"]]) for p in unit["provenance"]]
    sections.append(dict(name="Source references", body=describe(refs)))
    identity = [manifest["pack_id"], manifest["version"], unit, routes, refs, sections]
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    # The hash already covers the full unit and routes. Enrich display fields
    # after computing it so existing versioned reviews stay attached.
    for section, ev in zip(sections[1:], unit["evidence"]):
        if "metric" in section:
            section["condition"] = ev["condition"]
        section["routeVersion"] = routes.get(ev["id"], {}).get("recipe_version")
    return dict(networkDomain=unit.get("domain"), parameters=unit.get("parameters", []),
                actions=unit["interventions"], key=unit["id"], title=unit["title"], revision=unit["revision"],
                domain=manifest["pack_id"], packVersion=manifest["version"],
                alternatives=unit.get("competing_hypotheses", []),
                version=digest, sections=sections)


def build(root):
    from aiku.coverage import load_corpus, pinned_bindings

    packs, _ = load_corpus(root / "knowledge/packs")
    routes = pinned_bindings(packs, root / "examples/evidence-bindings",
                             root / "examples/capabilities", include_contract=True)
    return [unit_item(pack.manifest, unit, routes.get(uid, {}))
            for pack in packs.values() for uid, unit in pack.units.items()]


def counts(items):
    evidence = [s for i in items for s in i["sections"] if s.get("required")]
    return len({i["domain"] for i in items}), len(items), len(evidence), sum(s["bound"] for s in evidence)


def validate_snapshot(cases, items):
    totals = counts(items)
    if len(cases) != 26:
        raise ValueError("Expected AIKU suite with 26 cases")
    if totals != (16, 914, 3671, 3671):
        raise ValueError(f"Expected 16 packs, 914 units, 3671 required and 3671 bound. Got {totals}")
    revisions = {i["key"]: i["revision"] for i in items}
    for case in cases:
        for ref in case["rubric"]["reference_units"]:
            if revisions.get(ref["unit_id"]) != ref["revision"]:
                raise ValueError(f"Unresolved reference {ref}")
    return totals


def install(root):
    cases = load_suite(root / "examples/evaluation")
    items = build(root)
    totals = validate_snapshot(cases, items)
    CACHE.mkdir(parents=True, exist_ok=True)
    # Keep the validated suite and its matching units together across reimports.
    temporary = INDEX.with_suffix(".tmp")
    temporary.write_text(json.dumps(cases + items, ensure_ascii=False), encoding="utf-8")
    temporary.replace(INDEX)
    print(f"Imported {len(cases)} scenarios, {totals[1]} units and {totals[3]} synthetic routes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Path to AIKU v0.124.0 checkout")
    install(parser.parse_args().root)
