"""Optional Chromium smoke test. Uses a disposable review database."""
import tempfile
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
        page.click("#practiceTab")
        assert page.locator("#list button").count() == 914
        page.click("#tools summary")
        page.fill("#assignee", "Test")
        page.click("#assign button")
        page.get_by_text("Assigned to Test", exact=True).wait_for()
        page.check("#mine")
        assert page.locator("#list button").count() == 1
        page.fill("#assessment", "Check the missing evidence")
        page.click("#reveal")
        page.click("#chat summary")
        page.fill("#ask input", "evidence")
        page.click("#ask button")
        page.wait_for_selector("#transcript b")
        page.click("#coverageTab")
        assert page.locator("tbody tr").count() == 16
        page.click("#queue")
        page.fill("#search", "BENCH-10")
        page.fill("#assessment", "Check receiver reports")
        page.click("#reveal")
        page.click('[data-unit="ims.voice.media-one-way"]')
        page.select_option("#section", index=3)
        page.get_by_text("synthetic.voice_direction_gap", exact=False).first.wait_for()
        page.click("#queue")
    page.fill("#assessment", "Request offered demand")
    page.click("#reveal")
    page.select_option("#verdict", "Revise")
    page.fill("#replacement", "Test revision")
    page.fill("#rationale", "Test rationale")
    page.click("#review button")
    page.wait_for_selector("#status.ok")
    page.reload()
    page.wait_for_selector("#list button")
    page.click("#historyTab")
    page.get_by_text("Test revision").wait_for()
    page.fill("#name", "Second reviewer")
    page.locator("#name").blur()
    page.fill("#records textarea", "Baseline makes the proposal more specific.")
    page.click('button[value="Approved"]')
    page.get_by_text("Proposed replacement · Approved").wait_for()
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
