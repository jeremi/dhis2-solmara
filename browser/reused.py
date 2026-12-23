"""Open the reused dashboards in a real browser and list the charts without data.

Usage: python browser/reused.py <folder> [dashboard name ...]
"""

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from shots import open_browser, sign_in
from solmara_dhis2 import package
from solmara_dhis2.load import URL

EMPTY = re.compile(
    r"no data|nothing to show|there was a problem|not found|went wrong", re.IGNORECASE
)

# Requests that ask for names or the number of points, never for figures.
LABELS_ONLY = ("skipData=true", "pageSize=0")


def item_text(item):
    parts = [item.inner_text()]
    for handle in item.locator("iframe").element_handles():
        inside = handle.content_frame()
        parts.append(inside.locator("body").inner_text() if inside else "")
    return "\n".join(parts).strip()


def note_answer(response, empty, errors):
    """Maps show no text, so the answers of the server tell whether they are empty."""
    if response.status >= 400 and "staticContent" not in response.url:
        errors.append(f"{response.status} {response.url[:200]}")
    elif any(part in response.url for part in LABELS_ONLY):
        return
    elif "/analytics" in response.url and "json" in response.header_value(
        "content-type"
    ):
        body = response.json()
        if not (body.get("rows") or body.get("count") or body.get("features")):
            empty.append(response.url.split("/analytics", 1)[1][:260])


def main(folder, wanted):
    folder.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as play:
        browser = open_browser(play)
        # A tall window, because a chart loads only when it is on screen.
        page = browser.new_context(viewport={"width": 1500, "height": 4200}).new_page()
        responses, crashes = [], []
        page.on("pageerror", lambda e: crashes.append(str(e)[:200]))
        page.on("response", responses.append)
        sign_in(page)
        for dashboard in package.reused()["dashboards"]:
            name = dashboard["name"]
            if wanted and name not in wanted:
                continue
            page.goto("about:blank")
            responses.clear()
            crashes.clear()
            page.goto(f"{URL}/dhis-web-dashboard/#/{dashboard['id']}")
            page.wait_for_timeout(14000)
            page.screenshot(path=folder / f"{name.replace(' ', '-').lower()}.png")
            grid = next(
                (f for f in page.frames if f.locator(".react-grid-item").count()), None
            )
            if grid is None:
                raise SystemExit(f"{name}: no chart appeared")
            items = grid.locator(".react-grid-item").all()
            texts = [item_text(i) for i in items]
            silent = [t.splitlines()[0][:80] for t in texts if EMPTY.search(t)]
            empty, errors = [], list(crashes)
            for response in responses:
                note_answer(response, empty, errors)
            print(f"{name}: {len(items)} items, {len(silent)} without data", silent)
            for line in (*sorted(set(empty)), *sorted(set(errors))):
                print("   ", line)
            sys.stdout.flush()
        browser.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
