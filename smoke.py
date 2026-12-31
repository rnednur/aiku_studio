"""Optional Chromium smoke test. Uses a disposable review database."""
import tempfile
import json
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

from benchmark import CACHE
from studio import server


def scenario_walkthrough(page):
    page.click("#scenarioTab")
    page.click("#newScenario")
    page.fill("#caseTitle", "Slow download on a shared path")
    page.fill("#casePrompt", "A synthetic cohort reports slow downloads. What else would you check?")
    for pack, unit, text in [
        ("public.nr.dl-throughput", "nr.dl.prb-congestion", "Download performance is below baseline."),
        ("public.transport.core", "net.path.transport-boundary-loss", "A transport anomaly is reported."),
    ]:
        page.select_option("#casePack", pack)
        page.select_option("#caseUnit", unit)
        page.click("#addUnit")
        page.select_option("#caseMetric", "dl_throughput_below_baseline" if "nr." in pack else "path_anomaly_observed")
        page.click("#addMetric")
        page.locator("#chosenMetrics input[name=text]").last.fill(text)
    page.fill("#caseRationale", "Require independent confirmation across the path.")
    page.click("#freezeCase")
    page.click("[data-start]")
    page.wait_for_selector("#stepForm")
    assert page.locator(".stepCard").count() == 1
    assert "transport anomaly" not in page.inner_text("#scenarioStudio")
    page.select_option("#stageDecision", "insufficient_evidence")
    page.fill("#reasoning", "Compare against served demand.")
    page.click("#stepForm button")
    page.get_by_text("A transport anomaly is reported.", exact=True).wait_for()
    page.reload()
    page.click("#scenarioTab")
    page.click("[data-attempt]")
    page.select_option("#stageDecision", "insufficient_evidence")
    page.fill("#reasoning", "Check path direction and time alignment.")
    page.click("#stepForm button")
    page.wait_for_selector("#downloadRun")
    with page.expect_download() as saved:
        page.click("#downloadRun")
    replay = json.loads(saved.value.path().read_text())
    assert len(replay["baseline"]) == 2
    assert len({unit["pack"] for unit in replay["units"]}) == 2
    page.click("#library")
    page.click("[data-regress]")
    page.get_by_text("Baseline matched", exact=True).wait_for()
    page.click("#scenarioStudio summary")
    for name in ("tasks", "rubric"):
        with page.expect_download() as exported:
            page.click(f"[data-suite={name}]")
        suite = json.loads(exported.value.path().read_text())
        assert len(suite["cases"]) == 1
        assert ("reference_units" in suite["cases"][0]) == (name == "rubric")


def lab_walkthrough(page):
    page.click("#labTab")
    page.select_option("#suitePick","BENCH-01")
    with page.expect_download() as saved:
        page.click("#taskFile")
    tasks=json.loads(saved.value.path().read_text())
    assert len(tasks["cases"])==1 and "rubric" not in tasks
    page.click("#tryLab")
    for n in (1,2):
        page.get_by_text(f"Answer {n} of 2",exact=False).wait_for()
        assert page.locator("#scoreTable").count()==0
        page.check("#grade input[value=f1]")
        page.select_option("#grade [name=disposition]","insufficient_evidence")
        for name in ("relevant_hypothesis","unsupported_claim","premature","unsafe_action"):
            page.select_option(f"#grade [name={name}]", "no")
        page.fill("#grade textarea","Synthetic smoke test grade")
        page.click("#grade button")
    page.wait_for_selector("#scoreTable")
    assert page.locator("#scoreTable tbody tr").count()==10
    with page.expect_download() as report:
        page.click("#labDownload")
    result=json.loads(report.value.path().read_text())
    assert result["scores"]["mock_labels_present"]
    assert len(result["reviews"])==2


def exercise(page, url):
    page.goto(url)
    page.wait_for_selector("#assessment")
    assert page.locator("#list button").count() == 26
    page.fill("#name", "Test")
    if page.locator("#unitsTab").is_visible():
        lab_walkthrough(page)
        scenario_walkthrough(page)
        page.click("#exploreTab")
        page.fill("#question", "ims.voice.media-one-way")
        page.locator("#mapPanel [data-unit='ims.voice.media-one-way']").wait_for()
        page.click("[data-evidence='2']")
        assert "synthetic.voice_direction_gap" in page.inner_text("#evidenceDetail")
        assert page.locator("#contractPick option").count() > 0
        page.click("#actions summary")
        assert "No parameters mapped" in page.inner_text("#actions")
        page.locator("#mapPanel [data-explore='ims.voice.media-direction-mismatch']").first.click()
        page.click("#backNode")
        page.click("#sameSymptom")
        assert page.input_value("#findSymptom") == "voice_anomaly_observed"
        page.click("#practiceTab")
        assert page.locator("#list button").count() == 914
        page.click("#signals summary")
        page.click("#expert")
        page.get_by_text("Expertise updated.", exact=True).wait_for()
        page.locator("#tools summary").first.click()
        page.click("#suggested")
        page.get_by_text("Assigned to Test", exact=True).wait_for()
        page.check("#mine")
        assert page.locator("#list button").count() == 1
        page.fill("#assessment", "Check the missing evidence")
        page.click("#reveal")
        page.click("#chat summary")
        page.fill("#ask input", "evidence")
        page.click("#ask button")
        page.wait_for_selector("#transcript b")
        page.click("#dashboardTab")
        page.wait_for_selector("#inspectUnit")
        assert page.locator("#inspectUnit option").count() == 914
        assert page.locator(".level").count() == 6
        page.select_option("#inspectUnit", "ims.voice.media-one-way")
        page.locator(".path").first.wait_for()
        page.click("#validation summary")
        for key in ("vendor", "product", "release", "technology", "reference"):
            page.fill(f"#validateUnit [name={key}]", "demo")
        page.click("#validateUnit button[value=save]")
        page.get_by_text("Validation references · 1 event in selected scope", exact=True).wait_for()
        page.select_option("#dashPack", "public.ims.voice")
        assert page.locator("#inspectUnit option").count() == 54
        page.select_option("#gapFilter", "Disagreement")
        page.get_by_text("No matching units.", exact=True).wait_for()
        page.click("#coverageTab")
        assert page.locator("tbody tr").count() == 16
        page.click("#queue")
        page.fill("#search", "BENCH-10")
        page.fill("#assessment", "Check receiver reports")
        page.click("#reveal")
        page.click('#detail [data-unit="ims.voice.media-one-way"]')
        page.select_option("#section", index=3)
        page.locator("#detail").get_by_text("synthetic.voice_direction_gap", exact=False).first.wait_for()
        page.click("#queue")
    page.click("#traces summary")
    trace = json.loads(page.input_value("#traceInput"))
    trace.update(trace_id="run-42", outcome="failed", tools=["read_metric"])
    page.fill("#traceInput", json.dumps(trace))
    page.click("#importTrace")
    page.get_by_text("Trace imported.", exact=True).wait_for()
    page.fill("#assessment", "Request offered demand")
    page.click("#reveal")
    page.select_option("#traceLink", "run-42")
    page.fill("#rationale", "Test rationale")
    page.click("#draftChange")
    assert "Test rationale" in page.input_value("#replacement")
    page.fill("#replacement", "Test revision")
    page.get_by_role("button", name="Submit review").click()
    page.get_by_text("Review available in History.", exact=False).wait_for()
    page.reload()
    page.wait_for_selector("#list button")
    page.click("#historyTab")
    page.get_by_text("Test revision", exact=True).wait_for()
    if page.locator("#exploreTab").is_visible():
        page.click(".impact summary")
        assert page.locator(".impact [data-explore]").count() > 0
    page.fill("#name", "Second reviewer")
    page.locator("#name").blur()
    page.fill("#records textarea", "Baseline makes the proposal more specific.")
    page.click('button[value="Approved"]')
    page.get_by_text("Proposed replacement · Approved").wait_for()
    with page.expect_download() as download:
        page.click("[data-export]")
    proposal = json.loads(download.value.path().read_text())
    assert proposal["decision"] == "Approved" and proposal["trace"]["trace_id"] == "run-42"
    page.set_viewport_size({"width": 375, "height": 750})
    page.click("#queue")
    page.fill("#search", "BENCH-26")
    page.wait_for_selector("#assessment")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


with tempfile.TemporaryDirectory() as tmp, server(CACHE, Path(tmp) / "db", 0) as app:
    threading.Thread(target=app.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            exercise(browser.new_page(), f"http://127.0.0.1:{app.server_port}")
            browser.close()
    finally:
        app.shutdown()
