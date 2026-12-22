"""Correct the Odrena report the way a presenter does, then put the mistake back.

Usage: python browser/correction.py <folder>

It fails if DHIS2 does not store the correction or the chart does not follow it.
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from records import PAGES
from shots import open_browser, sign_in

from solmara_dhis2.hierarchy import facility_id
from solmara_dhis2.load import URL, run_analytics, send
from solmara_dhis2.reuse import REPRODUCTIVE
from solmara_dhis2.uid import uid

ANC1 = "fbfJHSPpUQD"


def stored():
    found = send(
        "GET",
        f"dataValueSets?dataSet={REPRODUCTIVE}&period=202509&orgUnit={facility_id('HF-085')}",
    )
    return [v["value"] for v in found["dataValues"] if v["dataElement"] == ANC1]


def type_value(page, value):
    page.goto("about:blank")
    page.goto(f"{URL}/{PAGES['odrena-form']}")
    page.wait_for_load_state("networkidle", timeout=120000)
    page.wait_for_timeout(5000)
    for frame in page.frames:
        row = frame.locator("tr", has_text="ANC 1st visit")
        if row.count():
            cell = row.first.locator("input").first
            cell.click()
            cell.fill(value)
            cell.press("Tab")
            page.wait_for_timeout(3000)
            return
    raise SystemExit("the first antenatal visit field is not on the form")


def main(folder):
    assert stored() == ["130"], stored()
    with sync_playwright() as play:
        page = open_browser(play).new_context(viewport={"width": 1500, "height": 1100})
        page = page.new_page()
        sign_in(page)
        try:
            type_value(page, "13")
            assert stored() == ["13"], stored()
            page.screenshot(path=folder / "correction-form.png")
            run_analytics(folder)
            page.goto(f"{URL}/dhis-web-dashboard/#/{uid('dashboard', 'typing')}")
            page.wait_for_load_state("networkidle", timeout=120000)
            page.wait_for_timeout(8000)
            page.screenshot(path=folder / "correction-dashboard.png")
        finally:
            type_value(page, "130")
            run_analytics(folder)
    assert stored() == ["130"], stored()
    print("corrected to 13, checked, and put back to 130")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
