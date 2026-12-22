import json
import re
from pathlib import Path

import pytest

from solmara_dhis2 import reuse

REUSED = Path(__file__).resolve().parents[1] / "metadata/reused.json"


@pytest.fixture(scope="module")
def reused():
    return json.loads(REUSED.read_text(encoding="utf-8"))


def test_no_people_places_or_sharing_survive(reused):
    text = json.dumps(reused, ensure_ascii=False)
    for word in ("username", "createdBy", "userGroupAccesses", "organisationUnits"):
        assert word not in text
    for name in ("Traore", "Wakiki", "Sierra", "Chiefdom", "chiefdom", "Freetown"):
        assert name not in text, name
    for items in reused.values():
        for item in items:
            sharing = item.get("sharing", {"users": {}, "userGroups": {}})
            assert not sharing["users"] and not sharing["userGroups"]


def test_ids_the_stories_rely_on_are_kept(reused):
    ids = {i["id"] for items in reused.values() for i in items}
    for key in (
        "BfMAe6Itzgt",
        "QX4ZTUbOt3a",
        "IpHINAT79UW",
        "WSGAb5XwJ3Y",
        "VBqh0ynB2wv",
        "FbKK4ofIv5R",
        "loEBZlcsTlx",
        "Uvn6LCg7dVU",
    ):
        assert key in ids, key


def test_indicators_that_would_mislead_are_gone(reused):
    """Births and BCG count where they happen, not where the family lives."""
    for item in reused["indicators"]:
        assert item["id"] not in reuse.BY_PLACE_OF_SERVICE


def test_every_reference_resolves(reused):
    ids = {i["id"] for items in reused.values() for i in items} | reuse.BUILT_IN
    missing = set()

    def walk(value):
        if isinstance(value, dict):
            if set(value) == {"id"} and value["id"] not in ids:
                missing.add(value["id"])
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)

    walk(reused)
    assert not missing


def test_children_can_have_several_vaccination_visits(reused):
    stage = next(s for s in reused["programStages"] if s["id"] == "ZzYYXq4fJie")
    assert stage["repeatable"] is True


def test_ids_are_valid(reused):
    for items in reused.values():
        for item in items:
            assert re.fullmatch(r"[A-Za-z][A-Za-z0-9]{10}", item["id"])
