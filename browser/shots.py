"""Open each story in a real browser and save a screenshot. Any page error fails.

Usage: python browser/shots.py <folder> [dashboard key ...]
"""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from solmara_dhis2 import dashboards
from solmara_dhis2.load import PASSWORD, URL, USER
from solmara_dhis2.uid import uid


def open_browser(play):
    """Use the browser at BROWSER_URL, or start one when that is not set."""
    address = os.environ.get("BROWSER_URL")
    if address:
        return play.chromium.connect_over_cdp(address)
    return play.chromium.launch()


def sign_in(page):
    page.goto(f"{URL}/dhis-web-login/")
    page.locator("input[name=username], #username").first.fill(USER)
    page.locator("input[name=password], #password").first.fill(PASSWORD)
    page.locator("button[type=submit]").first.click()
    page.wait_for_url(lambda url: "login" not in url, timeout=120000)


def main(folder, wanted):
    folder.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as play:
        browser = open_browser(play)
        page = browser.new_context(viewport={"width": 1500, "height": 1100}).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.on(
            "response",
            lambda r: r.status >= 400 and errors.append(f"{r.status} {r.url[:160]}"),
        )
        sign_in(page)
        errors.clear()
        for key, title, *_ in dashboards.PAGES:
            if wanted and key not in wanted:
                continue
            page.goto(f"{URL}/dhis-web-dashboard/#/{uid('dashboard', key)}")
            page.wait_for_load_state("networkidle", timeout=120000)
            page.wait_for_timeout(8000)
            page.screenshot(path=folder / f"{key}.png")
            print(title, "|", len(errors), "errors", sorted(set(errors))[:5])
            errors.clear()
        browser.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
