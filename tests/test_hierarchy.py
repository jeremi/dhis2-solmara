import json
import re
from collections import Counter

import pytest

from solmara_dhis2 import atlas, hierarchy
from solmara_dhis2.uid import uid


@pytest.fixture(scope="module")
def metadata():
    return hierarchy.build()


@pytest.fixture(scope="module")
def units(metadata):
    return {u["id"]: u for u in metadata["organisationUnits"]}


def depth(units, unit):
    return 1 if "parent" not in unit else 1 + depth(units, units[unit["parent"]["id"]])


def test_ids_are_stable_and_valid():
    assert uid("facility", "HF-002") == uid("facility", "HF-002")
    assert uid("facility", "HF-002") != uid("area", "HF-002")
    assert re.fullmatch(r"[A-Za-z][A-Za-z0-9]{10}", uid("facility", "HF-002"))


def test_every_id_is_unique_and_well_formed(metadata):
    ids = [o["id"] for objects in metadata.values() for o in objects]
    assert len(ids) == len(set(ids))
    assert all(re.fullmatch(r"[A-Za-z][A-Za-z0-9]{10}", i) for i in ids)


def test_four_levels_match_the_atlas(units):
    levels = Counter(depth(units, u) for u in units.values())
    assert levels == {1: 1, 2: 12, 3: 66, 4: 261}


def test_parents_come_before_children(metadata):
    seen = set()
    for u in metadata["organisationUnits"]:
        if "parent" in u:
            assert u["parent"]["id"] in seen, u["code"]
        seen.add(u["id"])


def test_codes_are_the_atlas_codes(units):
    codes = {u["code"] for u in units.values()}
    areas = atlas.table("data/administrative/solmara-administrative-areas.csv")
    facilities = atlas.table("data/health/facilities.csv")
    assert codes == {a["admin_code"] for a in areas if a["adm_level"] != "1"} | {
        f["id"] for f in facilities
    }
    for u in units.values():
        if u["code"].startswith("XS-") and len(u["code"]) == 10:
            assert units[u["parent"]["id"]]["code"] == u["code"][:7]


def test_names_fit_dhis2(units):
    for u in units.values():
        assert 0 < len(u["shortName"]) <= 50
        assert u["name"].strip() == u["name"]


def test_every_area_has_a_boundary_and_every_facility_a_point(units):
    for u in units.values():
        kind = u["geometry"]["type"]
        assert kind == ("Point" if u["code"][:2] != "XS" else "MultiPolygon")
        if kind == "Point":
            lon, lat = u["geometry"]["coordinates"]
            assert 78 < lon < 81 and -12 < lat < -9


def test_root_id_keeps_reused_charts_pointing_at_the_country(units):
    root = next(u for u in units.values() if "parent" not in u)
    assert (root["id"], root["code"], root["name"]) == ("ImspTQPwCqd", "XS", "Solmara")


def test_groups(metadata, units):
    groups = {g["id"]: g for g in metadata["organisationUnitGroups"]}
    sets = {s["name"]: s for s in metadata["organisationUnitGroupSets"]}
    members = {
        name: [
            Counter(m["id"] for m in groups[g["id"]]["organisationUnits"])
            for g in s["organisationUnitGroups"]
        ]
        for name, s in sets.items()
    }
    # A place belongs to exactly one group of each set.
    for name, counted in members.items():
        assert max(sum(counted, Counter()).values()) == 1, name
    provinces = sum(members["Province"], Counter())
    assert {units[i]["code"] for i in provinces} == {
        u["code"]
        for u in units.values()
        if len(u["code"]) == 7 and u["code"][:2] == "XS"
    }
    assert len(sets["Province"]["organisationUnitGroups"]) == 4
    sizes = {
        groups[g["id"]]["name"]: len(groups[g["id"]]["organisationUnits"])
        for g in sets["Facility Type"]["organisationUnitGroups"]
    }
    assert sizes == {
        "Hospital": 14,
        "Health centre": 102,
        "Nursing station": 145,
    }


def test_output_is_repeatable(tmp_path):
    for name in ("a", "b"):
        hierarchy.write(tmp_path / f"{name}.json")
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()
    assert json.loads((tmp_path / "a.json").read_text())["organisationUnits"]
