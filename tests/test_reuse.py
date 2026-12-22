import json
import re

import pytest

from solmara_dhis2 import hierarchy, package, reuse, swap


@pytest.fixture(scope="module")
def reused():
    return package.reused()


@pytest.fixture(scope="module")
def text(reused):
    return json.dumps(reused, ensure_ascii=False)


def test_no_person_or_private_field_survives(reused, text):
    for word in ("username", "createdBy", "lastUpdatedBy", "userGroupAccesses"):
        assert word not in text
    for name in ("Traore", "Wakiki", "Kamara"):
        assert name not in text
    assert not set(reuse.DROPPED_KINDS) & reused.keys()
    for items in reused.values():
        for item in items:
            sharing = item.get("sharing", {"users": {}, "userGroups": {}})
            assert not sharing["users"] and not sharing["userGroups"]


def test_no_sierra_leone_place_is_left(reused, text):
    rows = swap.mapping()
    old_ids = {r["oldId"] for r in rows} - {hierarchy.ROOT_ID}
    words = set(re.findall(r"[A-Za-z][A-Za-z0-9]{10}", text))
    assert not old_ids & words
    for word in ("Sierra", "Leone", "Freetown", "hiefdom", "OU_525"):
        assert word not in text, word
    names = swap.Swapper(rows).name_pattern
    solmara = {r["newName"] for r in rows}
    left = set()

    def walk(value, field=""):
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, list):
            for v in value:
                walk(v, field)
        elif isinstance(value, str) and field in swap.TEXT:
            left.update(m[0] for m in names.finditer(value))

    walk(reused)
    assert left <= solmara


def test_no_sierra_leone_coordinate_is_left(text):
    for field in ("longitude", "latitude", "geometry", "coordinates"):
        assert f'"{field}":' not in text, field


def test_every_reference_resolves(reused):
    known = reuse.BUILT_IN | reuse.defined(hierarchy.build(), set())
    known = reuse.defined(reused, known)
    missing = set()

    def walk(value):
        if isinstance(value, dict):
            if set(value) == {"id"} and value["id"] not in known:
                missing.add(value["id"])
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    walk(reused)
    assert not missing


def test_the_whole_demo_is_here(reused):
    """All of it but two of the 22 dashboards: see DROPPED_OBJECTS."""
    least = {
        "dataElements": 1037, "dataSets": 26, "programs": 14, "indicators": 77,
        "dashboards": 20, "visualizations": 284, "maps": 89,
        "eventVisualizations": 50,
    }  # fmt: skip
    for kind, number in least.items():
        assert len(reused[kind]) == number, kind


def test_only_satellite_maps_are_missing(reused):
    """Two of the 91 maps show night-time light, which Solmara does not have."""
    for saved in reused["maps"]:
        assert saved["mapViews"], saved["name"]
        for view in saved["mapViews"]:
            assert view["layer"] not in reuse.REAL_WORLD_LAYERS


def test_children_can_have_several_vaccination_visits(reused):
    stage = next(s for s in reused["programStages"] if s["id"] == "ZzYYXq4fJie")
    assert stage["repeatable"] is True


def test_no_dashboard_shows_removed_people_files_or_a_missing_app():
    for dashboard in package.reused()["dashboards"]:
        assert dashboard["dashboardItems"], dashboard["name"]
        for item in dashboard["dashboardItems"]:
            assert item.get("type") not in {None, "USERS", "RESOURCES", "APP"}
