# AIKU Knowledge Studio

Local SME review prototype for [AIKU](https://github.com/rnednur/aiku). Review a scenario independently, compare it with the published evaluation rubric and record a verdict or a proposed correction. Studio never writes to AIKU or executes network changes.

## v0.8 Agent Evaluation Lab

Use the full installation below. Existing full-corpus installations can update the branch and restart Studio without reimport. Back up studio.sqlite3 first. Opening the database adds a local experiments table. The lab uses the pinned AIKU package's paired scorer.

### Try the grading workflow

Enter a reviewer name, open **Evaluate**, then **Try a fabricated one-case demo**. Grade each response against the displayed rubric. Evidence facets are checkboxes. Select only facets the response actually mentions. Judge unsupported claims, premature conclusions and unsafe recommendations independently. Record your reasons. Return to the experiment list between grades to resume later.

The server randomizes answer order and withholds arm metadata until every response is graded. An answer may still reveal its origin. Use separate operators and reviewers for real comparisons. Names are self-declared. Submit only finalized judgments after resolving disagreements offline. The pilot accepts one final human label per response. Fabricated demo results exercise the arithmetic only.

### Compare with and without AIKU

1. Select one benchmark prompt for a trial, all 26 for a complete benchmark, or all current authored cases. Export prompts as tasks.json. A changed authored library requires a fresh export. Keep rubrics outside the agent context.
2. Use an approved harness or the optional CLI. With Ollama running on loopback, use your installed model name in place of MODEL. From the activated Studio environment run the following command.

```sh
python run_pair.py tasks.json --model MODEL --output private/pair-01.json
```

3. Under **Evaluate** select the identical suite and import the paired file. Leave the demo checkbox selected for synthetic responses or practice labels. Clear it only for actual runs with independent human review. An explicit synthetic flag in the file always marks a demo.
4. After grading, inspect per-case differences and export the private report or separate AIKU evaluation-review label files. The report includes responses, trace summaries, task and rubric content, reviewer names and notes. Keep all exports private.

The CLI defaults to no retrieval for A and the imported knowledge snapshot for B. It sends independent requests to localhost Ollama, interleaves arms with a fixed seed, uses the same task and instructions, and retrieves up to three notes by lexical overlap. It never sends the reference rubric. Snapshot IDs are content identifiers. The local runner measures retrieval plus inference latency, reports tokens if available and leaves USD cost unknown.

To compare models with identical context, add `--model-b MODEL_B --bundle-a private/evaluation/knowledge.json`. To compare two saved snapshots with the same model, supply `--bundle-a PATH_A --bundle-b PATH_B`. Each path must point to a full Studio knowledge.json. Use `none` for no retrieval. Use a new output file each time. Model tags can change, so retain exact model revisions separately.

### Harness import contract

Upload the paired file through the import form (8 MiB request limit). This is a proposed interchange format. No live OKF connection is required. The JSON root has the following fields.

- **tasks** contains the unchanged exported task object, including suite ID and version.
- **synthetic** is a boolean indicating a fabricated experiment.
- **arms** is an ordered array of two objects, A then B. Each has distinct **arm** name, **model** revision, **bundle** version or "none", **settings** string and **runs** array.
- Each run contains **case_id**, exact **prompt**, **answer**, **trace_id**, **latency_ms**, **tokens**, **cost_usd**, ordered **tools** (names only), and **retrieved** (unit IDs with revisions). Use null for unknown cost or tokens. Supply positive or zero measurements. Never include credentials, raw queries, tool arguments, customer identifiers or proprietary traces.

Each arm must contain the complete selected suite exactly once. Arm metadata is supplied by the operator. The lab cannot independently verify inference conditions. The first five metrics come from AIKU's score_paired. Premature conclusions are a separate SME judgment. Disposition accuracy compares the stated decision with the reference, and hypothesis recall measures whether any relevant mechanism was identified. Evidence recall pools facets. Neither proves field diagnostic accuracy. Missing costs or token counts suppress the corresponding arm average and difference. Latency and costs are descriptive per-case means. A small public suite does not establish significance or causation. Check held-out cases and keep other factors constant before attributing a change to AIKU.

## v0.7 Scenario Studio

Use the full installation below. Upgrading from v0.6 requires a one-time reimport to add structured evidence conditions. Stop Studio, back up studio.sqlite3 if it contains pilot data, then run these commands in your activated AIKU environment.

```sh
python knowledge.py private/aiku
python studio.py
```

The snapshot hash still covers the same source content. Existing reviews remain attached to unchanged units. The new SQLite tables store authored cases and attempts on the local workstation. The Scenarios tab requires a full corpus. The original 26 benchmark cases and generated practice exercises remain separate.

### Try a RAN and transport case

1. Enter a reviewer name. Open **Scenarios → Create scenario**. Describe a synthetic drop in download speed and ask which evidence would distinguish radio congestion from transport loss.
2. Add **nr.dl.prb-congestion** from **public.nr.dl-throughput** and **net.path.transport-boundary-loss** from **public.transport.core**. Append **dl_throughput_below_baseline** and **path_anomaly_observed** in that order. Set both flags to 1 and supply short, accurate observations in plain language.
3. Choose **Insufficient evidence** and explain why the symptoms alone cannot isolate a cause. Save the case and start a fresh attempt. Use invented observations only. The author is responsible for matching the displayed prose to normalized flags.
4. Record a disposition and reasoning before each reveal. Return to the library or reload after a submission to resume. Each submitted step is final. Unsubmitted text is temporary. Completed attempts show the SME trajectory, the author's expected decision and the AIKU evidence states at every step.
5. Use **Check for regressions** after a corpus update. Studio reevaluates each saved observation prefix against the current required conditions. Changed unit hashes and changed evidence results are reported separately. A missing unit prevents comparison. The original baseline remains immutable.
6. Export **tasks.json** and **rubric.json** from the same library version. These paired files use the AIKU evaluation suite format and flatten each case into one final prompt. The rubric carries the reference units, evidence facets and expected answer. Model inputs omit answer keys, reviewer names and normalized metric IDs unless included by the author in free text. Download the separate replay JSON for the progressive exercise, reviewer identity and saved reasoning. Keep replay data private.

### Evaluation boundaries

Each case accepts 1–5 hypotheses and 2–12 distinct required binary flags. Every step reveals one additional observation. Ages are relative to the same synthetic clock. Studio calls aiku.core.evaluate for each required predicate. Missing and stale observations remain unknown. This evaluates evidence predicates only. It does not compute an agent diagnosis, validate applicability, automatically grade prose or authorize an intervention.

Cases and attempts are immutable once submitted. Create a new case to revise a baseline. Local names and progressive disclosure support practice, not secure examination. Anyone with workstation access can inspect completed cases and export rubrics.

## v0.6 knowledge explorer

Open **Explore** after a full import. Existing snapshots still support search, evidence and relationship navigation. For the structured network domain, intervention and parameter fields, stop Studio and rerun `python knowledge.py private/aiku` using your existing AIKU checkout, then restart Studio. The additional display fields reuse the original version hash.

### Try a one-way voice investigation

1. Enter **Why is my voice call one way?** in the search field. Search ranks local title, ID and evidence terms using word frequency and a telecom synonym list. Check the matched terms. For a targeted lookup enter **ims.voice.media-one-way**.
2. Select the symptom to list other hypotheses with the same symptom metric. Pick **Evidence · e2** and inspect the recipe, predicate and scope. The source-contract selector groups other consumers of a versioned input by network domain and pack.
3. Expand **Investigation and parameter dependencies**. Studio shows only parameters explicitly listed by an intervention. An unmapped action does not imply a particular vendor setting. No commands are generated.
4. Open a competing hypothesis, then use **Previous unit** to return. Inspect related units across packs and follow a benchmark reference into the review queue. The unit ID opens the section review.
5. In **History & approvals**, expand **Review impact** on a revision. Unit proposals list related hypotheses and benchmark cases. Scenario proposals list their exact reference units. The preview describes possible review work and does not simulate a network outcome.

### Relationship rules

Competing links retain direction. Metric and parameter ID overlap are discovery hints. Recipe and source-contract matches use ID plus version. Shared benchmark links require a matching unit revision. Section-level impact limits metric and recipe comparisons to the proposed evidence section, retaining unit-level hypothesis, parameter and benchmark context. The graph does not infer physical topology or causation. Search and graph navigation run locally without an LLM.

Run `node --test test_graph.js` with Node 20 or later for the graph checks. Node is only needed for those tests.

## v0.5 readiness dashboard

After a full import, open **Readiness**. Existing v0.4 users can update the branch and restart Studio without rebuilding the snapshot. Back up your local SQLite file before upgrading. Startup of the first database connection adds the validation log.

Choose a pack and inspect a unit, for example **public.ims.voice** and **ims.voice.media-one-way**. Follow the metric and recipe paths to find other units using the same recipe. Click a maturity bar or select a gap to narrow the unit list. Select **Disagreement** to compare SME verdicts and rationales for the same section and version.

The dashboard uses these pilot rules. Only knowledge units count. Benchmark cases, practice exercises, earlier versions and stale approvals cannot raise a score.

| Level | What Studio counts |
|---|---|
| L0 Draft | No source reference listed |
| L1 Sources listed | A populated source section. Source accuracy still needs review. |
| L2 SME accepted | Every section has an Accept verdict and no other verdict. Unsafe unit traces prevent L2 and above. |
| L3 Data validated | L2 plus a synthetic route and vendor mapping reference for every required evidence section, followed by a data validation record |
| L4 Operationally validated | L3 plus a later operational validation record |
| L5 Policy qualified | L4 plus a later external policy qualification record |

Agreement counts sections with identical verdicts from at least two distinct normalized reviewer names, divided by all sections with at least two such names. Reviewers can agree that a section is unsafe. Names are self-declared. A single name never establishes agreement.

### Record validation references

Enter a reviewer name. Expand **Validation references** under the selected unit. Use an exact vendor, product, release and technology combination and opaque evidence IDs. For a local test use synthetic values. Record a mapping for each required section, followed by data, operations and policy references. The dashboard selects the saved scope. Without a scope the highest possible level is L2.

References are local attestations. Studio does not fetch external documents, authenticate reviewers, verify the underlying evidence or grant network access. A mapping reference should identify a reviewed vendor overlay with document revision, source definition and harness recipe mapping. Do not paste credentials, raw queries, customer data or proprietary mapping content.

The log is append-only. Changing or withdrawing a reference invalidates downstream records until fresh references are entered in order. Exact scope and snapshot version must match. Reimporting changed knowledge starts a new assessment. A shared recipe is a dependency worth checking, not proof of a shared failure.

## v0.4 review workflow

Existing installations can update the feature branch and restart Studio. No snapshot rebuild is required. The local SQLite database gains expertise, trace and review-link tables when opened. Back up the database before upgrading if your pilot records matter.

1. Enter your reviewer name. In **Practice**, expand **Priority** and select **Add to my expertise**. Repeat in other packs or domains to build a profile. Under **Assign reviewer**, Studio suggests a registered expert with the fewest current incomplete assignments. Matching uses the exact domain or pack label. Completed items are excluded for that reviewer, ties use normalized names, and assignment stays manual.
2. Open **Execution traces** for a case. For a synthetic test, use the template, change the trace ID to run-42 and the outcome to failed, then import. The score increases by 35. Open **Priority** for the breakdown.
3. Complete the independent assessment, reveal the reference and attach run-42. Describe the correction in the rationale and select **Draft a revision from feedback**. This starts with the original section plus your review note. Edit the proposed text before submitting. Existing replacement text is preserved.
4. Under **History & approvals**, inspect the line diff, have a second reviewer decide and export the proposal JSON. The export includes the original, proposed wording, item version, trace summary, rationale and decision. It may contain sensitive review text. Keep exports private. No file is applied to AIKU.

### Priority and conflict checks

Priority is an additive review heuristic. A safety concern contributes 100 points, failed trace 35, possible conflict 25, unlinked required evidence 20, abstention or evidence request 15, pending proposal 10 and unreviewed item 5. Each signal counts once per current item version. These weights are pilot defaults. A past unsafe verdict continues to count for that version. Uncheck **Highest priority first** to restore source order.

**Possible conflicts only** compares required numeric equality conditions on the same metric and measurement unit within one pack. Follow the peer links to inspect the opposing values. Different cohorts, time windows and competing hypotheses can explain the difference. The check does not interpret free text or inequalities. It reads the condition block retained in existing snapshots. An empty list is possible.

### Proposed OKF trace adapter v1

There is no live OKF connection. To adapt a trusted harness export, map an approved execution summary to the JSON template displayed in Studio. Use the exact Studio item key and snapshot hash from that template. The bundle ID and version are supplied by the caller and are not independently verified. The optional local model does not receive attached trace records.

For scripted ingestion on the same workstation, POST an application/json object with one **trace** property containing the template object to **/api/trace**. The seven required fields are trace_id, bundle_id, bundle_version, key, version, outcome and tools. Outcomes are ok, failed, abstained or unsafe. Tools is an ordered array of up to 50 names. The adapter accepts identifiers only (letters, digits and _ . / : @ + -), rejects extra trace fields, duplicate IDs for an item version and stale versions, and never executes trace content. Use opaque identifiers without customer information. Keep raw arguments, queries, credentials and results outside Studio.

## v0.3 pilot

If you already imported v0.2, update the branch and restart Studio. The existing snapshot and reviews work without reimport. New SQLite tables are created on first use. Keep the server on loopback. Names are self-declared, so this is a workflow demonstration on one trusted workstation.

1. Enter a reviewer name. In **Practice**, each imported unit has a generated missing-evidence exercise. These 914 template-based cases use the source symptom and hypothesis. They are separate from the 26 curated benchmark cases and should not be used to measure independent model accuracy.
2. Expand **Assign reviewer**, enter an SME name and save. **Assigned to me** filters the current tab by the reviewer name. Assignments attach to one item version, can be reassigned or removed, and do not enforce access or send notifications.
3. Enter an assessment and reveal the reference. Open **Ask AIKU** and try “What evidence is required?” or “Competing hypotheses”. Knowledge sections also support questions. Default search returns matching passages from the selected item and exact referenced units. Each response identifies source IDs and version hashes. Chat is temporary and clears on reload.
4. Choose **Revise**, propose replacement text and submit. Change the reviewer name to a second SME and open **History & approvals**. Inspect the original and replacement, give a reason and approve or reject. Each current proposal gets one final decision. Studio prevents the same reviewer name from deciding their own proposal. Decisions remain local and never publish or execute changes.

### Optional local model chat

With Ollama already running on loopback and a suitable model installed, set AIKU_LOCAL_MODEL to its installed model name when starting Studio. For example, run `AIKU_LOCAL_MODEL=my-installed-model python studio.py` with your model name substituted. Studio sends the question, up to three previous exchanges and selected evidence excerpts to the local Ollama chat API. Use a locally hosted model suitable for your data. Answers can be wrong. Check the cited sections before reviewing. Unset the variable to return to local passage search. Automated tests simulate the model API.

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
4. Open **History & approvals** to verify the original evidence section and your rationale. Restart Studio to check persistence.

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
4. Submit and open History. Compare your independent assessment, the original rubric and any proposed replacement. A completed review records feedback only. Decisions stay local and publishing is outside this prototype.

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
