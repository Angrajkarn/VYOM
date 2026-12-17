import os
import shutil

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("chromium"))
    page = b.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(os.getenv("VYOM_TEST_URL", "http://127.0.0.1:8765"))
    page.wait_for_selector("#palette button", timeout=4000)
    assert page.title() == "VYOM · Workspace"
    assert page.locator("header").inner_text().strip() == "VYOM"
    assert page.locator("header img").evaluate("img => img.naturalWidth") == 1024
    page.screenshot(path="../workspace.png")
    page.fill("#goal", "deduplicate then sort and count")
    page.fill("#source", "beta\nalpha\nbeta")
    page.click("#preview")
    page.wait_for_selector(".step")
    page.click("#run")
    page.wait_for_selector(".completed", timeout=5000)
    assert "alpha\nbeta" in page.inner_text("#detail")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth<=375")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.click("#new")
    page.fill("#goal", "sort then review then count")
    page.fill("#source", "b\na")
    page.click("#options summary")
    page.select_option("#priority", "5")
    page.select_option("#mode", "local")
    page.click("#run")
    page.get_by_text("Review step 2", exact=True).wait_for(timeout=5000)
    page.get_by_role("button", name="Approve", exact=True).click()
    page.wait_for_selector(".completed", timeout=5000)
    assert "priority 5" in page.inner_text("#detail")
    page.click("#performance")
    page.get_by_text("verified steps total", exact=True).wait_for(timeout=4000)
    if os.getenv("VYOM_DESKTOP") == "1":
        page.click("#new")
        page.fill("#goal", "desktop")
        page.fill("#source", "Verified VYOM desktop preview")
        page.click("#run")
        page.get_by_role("button", name="Approve", exact=True).click()
        page.wait_for_selector("#detail img", timeout=12000)
        assert page.locator("#detail img").evaluate("img=>img.naturalWidth>0")
        page.screenshot(path="../desktop-ui.png")
    assert not errors, errors
    b.close()
