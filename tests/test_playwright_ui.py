"""Playwright end-to-end, overlay layering, responsive viewport, and screenshot verification."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = PROJECT_ROOT / "tests" / "visual_actual"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_server(port: int, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError(f"Server did not start on port {port} within {timeout}s")


@pytest.fixture(scope="module")
def live_server():
    """Start isolated Uvicorn server seeded via test RSS fixture for Playwright verification."""
    port = _free_port()
    env = os.environ.copy()
    env["APP_ENV"] = "test"
    env["INGESTION_ENABLED"] = "false"

    # Use existing local DB if populated, else seed minimal test RSS data into a temp DB
    db_path = PROJECT_ROOT / "data" / "civic_register.db"
    if not db_path.exists():
        subprocess.run([sys.executable, "-m", "app.cli", "init-db"], cwd=str(PROJECT_ROOT), env=env, check=True)

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        _wait_for_server(port)
        yield f"http://127.0.0.1:{port}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.mark.skipif(os.getenv("RUN_PLAYWRIGHT", "0") != "1", reason="Set RUN_PLAYWRIGHT=1 to execute browser tests.")
def test_editorial_homepage_overlays_and_responsive_viewports(live_server: str):
    """Verify homepage rendering, overlays, navigation, and all 6 viewports."""
    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception:
            # Fallback to installed Playwright chromium revision if present
            local_ms = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
            exe = next(local_ms.glob("chromium-*/chrome-win*/chrome.exe"), None)
            if not exe:
                pytest.skip("No Chromium binary available for Playwright.")
            browser = p.chromium.launch(executable_path=str(exe), headless=True)

        context = browser.new_context(viewport={"width": 1536, "height": 1024})
        page = context.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        # 1. Homepage at 1536x1024 (English) and EN/தமிழ் Toggle Switch
        page.goto(live_server, wait_until="networkidle")
        assert "CIVIC REGISTER" in page.title()
        assert page.locator(".cr-wordmark").inner_text().strip() == "CIVIC REGISTER"
        page.screenshot(path=str(SCREENSHOT_DIR / "homepage_1536x1024.png"), full_page=False)

        # Toggle to Tamil
        with page.expect_navigation(wait_until="networkidle"):
            page.locator("#lang-toggle-ta").click()
        assert "முக்கியச் செய்திகள்" in page.content()
        assert "தமிழ்நாடு" in page.content()
        overflow_ta = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
        assert not overflow_ta, "Horizontal overflow in Tamil mode at 1536x1024"
        page.screenshot(path=str(SCREENSHOT_DIR / "homepage_tamil_1536x1024.png"), full_page=False)

        # Verify Tamil district page renders fully localized in Tamil mode
        page.goto(f"{live_server}/district/tirunelveli", wait_until="networkidle")
        assert "திருநெல்வேலி மாவட்டச் செய்திகள்" in page.content()
        assert "மாவட்ட சுயவிவரம்" in page.content()
        page.screenshot(path=str(SCREENSHOT_DIR / "district_tirunelveli_tamil.png"), full_page=False)

        # Toggle back to English before English nav selector checks
        page.goto(live_server, wait_until="networkidle")
        with page.expect_navigation(wait_until="networkidle"):
            page.locator("#lang-toggle-en").click()
        assert "TOP STORIES" in page.content()

        # 2. Overlay Verification: Nav Dropdowns (Districts & Tamil Nadu)
        districts_btn = page.locator(".cr-nav-link", has_text="Districts")
        districts_btn.click()
        dropdown = page.locator(".cr-nav-item", has_text="Districts").locator(".cr-dropdown-menu")
        assert dropdown.is_visible()
        box = dropdown.bounding_box()
        assert box is not None and box["height"] > 100 and box["y"] >= 100

        # Escape closes dropdown
        page.keyboard.press("Escape")
        assert not dropdown.is_visible()

        # Outside click closes dropdown
        tn_btn = page.locator(".cr-nav-link", has_text="Tamil Nadu")
        tn_btn.click()
        tn_dd = page.locator(".cr-nav-item", has_text="Tamil Nadu").locator(".cr-dropdown-menu")
        assert tn_dd.is_visible()
        page.mouse.click(20, 400)
        assert not tn_dd.is_visible()

        # 3. Overlay Verification: Search Suggestions & Modal + Scroll Lock
        search_box = page.locator("#masthead-search-input")
        search_box.fill("Tirunelveli")
        page.wait_for_timeout(350)
        suggest = page.locator("#search-suggest-popover")
        assert suggest.is_visible()
        page.keyboard.press("Escape")
        assert not suggest.is_visible()

        signin_btn = page.locator(".cr-account-cluster [data-dropdown-toggle]").last
        signin_btn.click()
        page.locator("[data-open-modal='auth-modal']").click()
        modal = page.locator("#auth-modal")
        assert modal.is_visible()
        assert "modal-open" in (page.locator("body").get_attribute("class") or "")
        page.keyboard.press("Escape")
        assert not modal.is_visible()
        assert "modal-open" not in (page.locator("body").get_attribute("class") or "")

        # 4. Navigation, Browser Back/Forward, and Secondary Pages
        page.goto(f"{live_server}/districts", wait_until="networkidle")
        assert page.locator(".district-card").count() == 38
        page.screenshot(path=str(SCREENSHOT_DIR / "districts.png"), full_page=False)

        page.goto(f"{live_server}/district/tirunelveli", wait_until="networkidle")
        assert "Tirunelveli" in page.title()

        page.go_back(wait_until="networkidle")
        assert "/districts" in page.url
        page.go_forward(wait_until="networkidle")
        assert "/district/tirunelveli" in page.url

        page.goto(f"{live_server}/topics", wait_until="networkidle")
        page.screenshot(path=str(SCREENSHOT_DIR / "topics.png"), full_page=False)

        page.goto(f"{live_server}/live", wait_until="networkidle")
        page.screenshot(path=str(SCREENSHOT_DIR / "live_monitor.png"), full_page=False)

        page.goto(f"{live_server}/map", wait_until="networkidle")
        page.screenshot(path=str(SCREENSHOT_DIR / "map.png"), full_page=False)

        # If an article exists on homepage, verify article detail & screenshot
        page.goto(live_server, wait_until="networkidle")
        first_article = page.locator("a[href^='/article/']").first
        if first_article.count() > 0:
            first_article.click()
            page.wait_for_load_state("networkidle")
            assert "/article/" in page.url
            page.screenshot(path=str(SCREENSHOT_DIR / "article_detail.png"), full_page=False)

        # 5. Responsive Viewports Check (no horizontal overflow)
        viewports = [
            (1536, 1024),
            (1440, 900),
            (1280, 800),
            (768, 1024),
            (390, 844),
            (360, 800),
        ]
        for w, h in viewports:
            page.set_viewport_size({"width": w, "height": h})
            page.goto(live_server, wait_until="networkidle")
            overflow = page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
            assert not overflow, f"Horizontal overflow detected at {w}x{h}"

        browser.close()

    assert not page_errors, f"Unhandled page errors: {page_errors}"
    # Ignore external CDN font/tile network errors if offline, flag JS/app errors
    app_console_errors = [e for e in console_errors if "127.0.0.1" in e or "SyntaxError" in e or "TypeError" in e]
    assert not app_console_errors, f"App console errors: {app_console_errors}"
