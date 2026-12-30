# AIKU Knowledge Studio

Local SME review prototype for [AIKU](https://github.com/rnednur/aiku). Review a scenario independently, compare it with the published evaluation rubric and record a verdict or a proposed correction. Studio never writes to AIKU or executes network changes.

## Start with the full AIKU corpus

Use Python 3.11+ and Git. From the Studio repository root on macOS or Linux, create an isolated environment and a separate copy of the pinned AIKU repository. The following commands leave any existing AIKU working tree untouched.

```sh
python3 -m venv .venv
. .venv/bin/activate
git clone https://github.com/rnednur/aiku.git private/aiku
git -C private/aiku checkout --detach 9e5c4200484ce76d4934e7aa9187d26993ab01bb
python -m pip install ./private/aiku
python knowledge.py private/aiku
python studio.py
```

Open http://127.0.0.1:8000. For subsequent starts, activate the environment and run `python studio.py`. If you already have AIKU v0.124.0, skip the clone and checkout and replace `private/aiku` with that checkout in the install and import commands. Leave AIKU_RECIPES unset for this mode.

### Five-minute walkthrough

1. Enter a reviewer name, search for BENCH-10 and record a hypothesis for one-way audio. Reveal the reference.
2. Open **ims.voice.media-one-way**. From the section list select **Evidence · e2**. Inspect the recipe, capability, source versions and required scope. Try a competing hypothesis or search Knowledge for **synthetic.voice_direction_gap**.
3. Submit **Need evidence** with a reason. Open **Coverage** and find **public.ims.voice**. Your reviewed section count should increase by one. The number of linked routes stays the same.
4. Open **History** to verify the original evidence section and your rationale. Restart Studio to check persistence.

### What the importer checks

Studio calls AIKU's own load_corpus and pinned_bindings functions. It checks the 26 evaluation cases against unit revisions and requires 16 packs, 914 draft units and 3,671 required evidence items with exact synthetic routes. It replaces private/evaluation/knowledge.json only after validation. A failed import leaves the last successful snapshot intact.

Reimport with the server stopped to pick up changes. Reviews are tied to the imported snapshot of a unit, including source references and routes. Editing upstream files has no effect until reimport. To return to scenario-only mode, move knowledge.json out of private/evaluation and run the lightweight setup below.

## Start with scenarios only

Python 3.10+ with SQLite. No third-party packages required for the app.

```sh
python benchmark.py
python studio.py
```

Open http://127.0.0.1:8000 in a browser. Set PORT to change the port.

The first command downloads only tasks.json and rubric.json from [AIKU's pinned evaluation suite](https://github.com/rnednur/aiku/tree/9e5c4200484ce76d4934e7aa9187d26993ab01bb/examples/evaluation), verifies checksums and caches the pair in private/evaluation. The app works offline afterward. To use an existing local checkout instead, skip the download and run the following from a sibling directory layout.

```sh
AIKU_RECIPES=../aiku/examples/evaluation python studio.py
```

## Try BENCH-01

1. Enter your reviewer name and open the downlink scenario. Write which observations would distinguish demand from a service bottleneck.
2. Reveal the hypothesis, evidence facets, expected disposition and decision rubric. Check the referenced units and revisions.
3. Choose Accept, Revise, Unsafe or Need evidence. Explain the verdict. Revise requires replacement text for the decision rubric.
4. Submit and open History. Compare your independent assessment, the original rubric and any proposed replacement. A completed review records feedback only. Approval and publication are outside this prototype.

The 26 public synthetic cases in suite v0.3.0 are development examples. Short navigation titles and domain filters are Studio labels. The reference is a static rubric, not a live agent response. Reveal is a UI convention. The browser receives the rubric up front.

## Review Markdown

```sh
AIKU_RECIPES=/path/to/approved/recipes python studio.py
```

Use a dedicated directory of UTF-8 Markdown files. Studio scans recursively, treats first-level folders as domains and splits plain text at level-two headings. This lightweight reader does not parse fenced code blocks or validate OKF schemas. A directory containing tasks.json is treated as an evaluation suite instead.

## Scope and storage

Run on a trusted workstation only. The server binds to loopback. Names are self-declared, all local users can see history and there is no login or role enforcement. Do not expose this server to a network. Use synthetic content during the pilot.

SQLite stores full reviewed snapshots in studio.sqlite3, including reviewer names and notes. Keep this file private. The browser remembers the reviewer name. Drafts are temporary. One review per name, section, source and version is supported. New content versions reset completion and preserve prior history. Use a stable source directory. The app reads the complete source and history on each load and is intended for small review sets.

## Verify

```sh
python benchmark.py
python -m unittest -v
# Optional full validation against a local checkout with aiku-knowledge installed
AIKU_ROOT=private/aiku python -m unittest test_knowledge.KnowledgeTest.test_corpus
```

The integration test skips when the benchmark cache is missing. Optional browser smoke test in a development environment with Playwright and Chromium installed:

```sh
python -m pip install playwright
python -m playwright install chromium
python smoke.py
```
