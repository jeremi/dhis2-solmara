"""Open the named records and lists used in the stories and save screenshots.

Usage: python browser/records.py <folder>
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from shots import open_browser, sign_in

from solmara_dhis2.hierarchy import facility_id
from solmara_dhis2.load import URL
from solmara_dhis2.records import CHILDREN, MOTHERS
from solmara_dhis2.reuse import REPRODUCTIVE
from solmara_dhis2.uid import uid


def record(key, programme, facility):
    return (
        f"enrollment?enrollmentId={uid('enrollment', key)}&programId={programme}"
        f"&teiId={uid('person', key)}&orgUnitId={facility_id(facility)}"
    )


PAGES = {
    "elvessa": record("ELVESSA", MOTHERS, "HC-001"),
    "nela": record("NELA", CHILDREN, "HC-001"),
    "casimo": record("CASIMO", CHILDREN, "HC-001"),
    "pyr-list": f"?programId={CHILDREN}&orgUnitId={facility_id('HF-012')}"
    f"&selectedTemplateId={uid('workinglist', 'waiting')}",
    "odrena-form": "apps/aggregate-data-entry#/"
    f"?dataSetId={REPRODUCTIVE}&orgUnitId={facility_id('HF-085')}&periodId=202509",
}


def main(folder):
    with sync_playwright() as play:
        browser = open_browser(play)
        page = browser.new_context(viewport={"width": 1500, "height": 1300}).new_page()
        page.on("pageerror", lambda e: print("page error:", str(e)[:200]))
        sign_in(page)
        for name, address in PAGES.items():
            if not address.startswith("apps"):
                address = f"dhis-web-capture/#/{address}"
            page.goto(f"{URL}/{address}")
            page.wait_for_load_state("networkidle", timeout=120000)
            page.wait_for_timeout(6000)
            page.screenshot(path=folder / f"record-{name}.png")
            text = " ".join(f.locator("body").inner_text() for f in page.frames)
            print(name, "|", " / ".join(text.split("\n"))[:700])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
