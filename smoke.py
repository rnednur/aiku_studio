"""Optional Chromium smoke test. Uses a disposable review database."""
import tempfile
import json
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

from benchmark import CACHE
from studio import server


def exercise(page, url):
    page.goto(url)
    page.wait_for_selector("#assessment")
    assert page.locator("#list button").count() == 26
    page.fill("#name", "Test")
    if page.locator("#unitsTab").is_visible():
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
