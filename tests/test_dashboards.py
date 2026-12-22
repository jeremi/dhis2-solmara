import json
from collections import Counter, defaultdict

from solmara_dhis2 import additions, dashboards, figures, package, world


def test_saved_items_point_at_things_that_exist():
    metadata = package.build()
    known = {i["id"] for items in metadata.values() for i in items}
    for item in dashboards.visualizations():
        for part in item["columns"] + item["rows"] + item["filters"]:
            for i in part["items"]:
                if part["dimension"] == "dx":
                    assert i["id"].split(".")[0] in known, item["name"]
                if part["dimension"] == "ou":
                    assert i["id"].startswith("LEVEL-") or i["id"] in known
    saved = {v["id"] for v in dashboards.visualizations() + dashboards.maps()}
    for page in dashboards.dashboards():
        for item in page["dashboardItems"]:
            for field in ("map", "visualization"):
                assert field not in item or item[field]["id"] in saved


def test_each_district_wins_on_one_measure_in_the_midwife_story():
    births, midwives, trip = Counter(), Counter(), defaultdict(int)
    for v in figures.all_values():
        district = world.facilities()[v.facility].district
        if v.element == additions.BIRTHS and v.period == "2026":
            births[district] += v.value
        if v.element == additions.TRIP and v.period == "2026":
            trip[district] = max(trip[district], v.value)
        if v.element == figures.MIDWIVES and v.period == "2026S1":
            midwives[district] += v.value
    three = ("XS-0103", "XS-0302", "XS-0303")
    assert max(three, key=lambda d: births[d] / midwives[d]) == "XS-0103"
    assert max(three, key=trip.get) == "XS-0302"
    assert max(three, key=births.get) == "XS-0303"


def test_ids_do_not_clash():
    items = dashboards.visualizations() + dashboards.maps() + dashboards.dashboards()
    ids = [i["id"] for i in items]
    assert len(ids) == len(set(ids))
    assert "Sierra" not in json.dumps(items)
