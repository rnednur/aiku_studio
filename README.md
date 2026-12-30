# AIKU Knowledge Studio

Local SME review prototype for [AIKU](https://github.com/rnednur/aiku). Review a scenario independently, compare it with the published evaluation rubric and record a verdict or a proposed correction. Studio never writes to AIKU or executes network changes.

## Start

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
```

The integration test skips when the benchmark cache is missing. Optional browser smoke test in a development environment with Playwright and Chromium installed:

```sh
python -m pip install playwright
python -m playwright install chromium
python smoke.py
```
