"""Capture uniform high-resolution 1920x1080 (16:9) screenshots of CIVIC REGISTER features."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SHOWCASE_DIR = PROJECT_ROOT / "showcase_screenshots"
SCREENSHOT_DIR = PROJECT_ROOT / "screenshots"
MAIN_SCREENSHOTS = (
    "01_homepage_english.png",
    "02_homepage_tamil.png",
    "08_local_news_map.png",
    "14_source_comparison.png",
)
TARGET_WIDTH = 1920
TARGET_HEIGHT = 1080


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
    raise RuntimeError(f"Server did not start on port {port}")


def _launch_browser(p):
    try:
        return p.chromium.launch(headless=True)
    except Exception:
        local_ms = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
        exe = next(local_ms.glob("chromium-*/chrome-win*/chrome.exe"), None)
        if not exe:
            raise RuntimeError("No Chromium executable found for Playwright.")
        return p.chromium.launch(executable_path=str(exe), headless=True)


def main() -> None:
    SHOWCASE_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in SHOWCASE_DIR.glob("*.png"):
        old_png.unlink()
    for old_png in SCREENSHOT_DIR.glob("*.png"):
        old_png.unlink()

    port = _free_port()
    env = os.environ.copy()
    env["APP_ENV"] = "test"
    env["INGESTION_ENABLED"] = "false"

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    base_url = f"http://127.0.0.1:{port}"

    try:
        _wait_for_server(port)
        with sync_playwright() as p:
            browser = _launch_browser(p)

            # Public visitor context (1920x1080, 16:9)
            ctx = browser.new_context(viewport={"width": TARGET_WIDTH, "height": TARGET_HEIGHT}, device_scale_factor=1)
            page = ctx.new_page()

            def snap(filename: str, path: str, wait_ms: int = 400) -> None:
                page.goto(f"{base_url}{path}", wait_until="networkidle")
                page.wait_for_timeout(wait_ms)
                page.screenshot(path=str(SHOWCASE_DIR / filename), full_page=False)

            # 1. Homepage (English)
            snap("01_homepage_english.png", "/")

            # Discover an article ID & multi-source cluster ID dynamically
            article_href = page.locator("a[href^='/article/']").first.get_attribute("href") or "/article/1"
            snap("07_article_detail.png", article_href)

            # 2. Switch to Tamil via Masthead Toggle
            page.goto(base_url, wait_until="networkidle")
            with page.expect_navigation(wait_until="networkidle"):
                page.locator("#lang-toggle-ta").click()
            page.wait_for_timeout(400)
            page.screenshot(path=str(SHOWCASE_DIR / "02_homepage_tamil.png"), full_page=False)
            snap("06_district_tirunelveli_tamil.png", "/district/tirunelveli")

            # Switch back to English for English feature captures
            page.goto(base_url, wait_until="networkidle")
            with page.expect_navigation(wait_until="networkidle"):
                page.locator("#lang-toggle-en").click()
            page.wait_for_timeout(300)

            # 3. Core News & Intelligence Features
            snap("03_tamil_nadu_feed.png", "/tamil-nadu")
            snap("04_districts_directory.png", "/districts")
            snap("05_district_tirunelveli.png", "/district/tirunelveli")
            snap("08_local_news_map.png", "/map", wait_ms=800)
            snap("09_live_news_monitor.png", "/live", wait_ms=600)
            snap("10_breaking_developing.png", "/breaking")
            snap("11_topic_intelligence.png", "/topics", wait_ms=800)
            snap("12_emerging_trends.png", "/trends", wait_ms=800)
            snap("13_story_clusters.png", "/clusters")
            snap("14_source_comparison.png", "/compare")

            # 4. Authenticated Reader & Newsroom Admin Features
            page.goto(base_url, wait_until="networkidle")
            resp = page.request.post(
                f"{base_url}/api/auth/login",
                data={"email": "editor@civicregister.local", "password": "ChangeMe123!"},
            )
            assert resp.ok, f"Admin login failed: {resp.status}"

            snap("15_alerts_subscriptions.png", "/alerts")
            snap("16_admin_overview.png", "/admin", wait_ms=800)
            snap("17_admin_sources.png", "/admin/sources")
            snap("18_admin_ingestion.png", "/admin/ingestion")

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    # Verify all 18 showcase screenshots are exact 1920x1080 (16:9) and copy the main 4 to screenshots/
    files = sorted(SHOWCASE_DIR.glob("*.png"))
    assert len(files) == 18, f"Expected 18 screenshots, found {len(files)}"
    for png in files:
        with Image.open(png) as im:
            assert im.size == (TARGET_WIDTH, TARGET_HEIGHT), f"{png.name} has size {im.size}, expected {(TARGET_WIDTH, TARGET_HEIGHT)}"
            print(f"{png.name}: {im.size[0]}x{im.size[1]} ({im.size[0]/im.size[1]:.4f})")
        if png.name in MAIN_SCREENSHOTS:
            shutil.copy2(png, SCREENSHOT_DIR / png.name)


if __name__ == "__main__":
    main()
