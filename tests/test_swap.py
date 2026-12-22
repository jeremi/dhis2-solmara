from collections import Counter

from solmara_dhis2 import hierarchy, swap


def test_every_old_place_has_a_new_one_of_the_same_level():
    levels = {}
    for unit in hierarchy.build()["organisationUnits"]:
        parent = unit.get("parent", {}).get("id")
        levels[unit["id"]] = levels[parent] + 1 if parent else 1
    rows = swap.mapping()
    assert len(rows) == 1332
    for r in rows:
        assert levels[r["newId"]] == int(r["level"])
    # Western Area has two chiefdoms and Navaro has more communes, so a few new
    # places stand for nothing old.
    assert len(set(levels) - {r["newId"] for r in rows}) <= 5


def test_places_are_shared_evenly():
    used = Counter(r["newId"] for r in swap.mapping() if r["level"] == "4")
    assert max(used.values()) <= 20


def test_ids_and_names_are_swapped_in_text_and_formulas():
    s = swap.Swapper(swap.mapping())
    bo = "O6uvpzGd5pu"
    new = s.ids[bo]
    before = {
        "name": "ANC in Bo and Bonthe, Sierra Leone",
        "organisationUnits": [{"id": bo}, {"id": "ImspTQPwCqd"}, {"id": bo}],
        "filter": f"ou:{bo};LEVEL-3",
        "url": "bo-Bo-chart",
        "code": "BO",
    }
    after = s.swap(before)
    assert after["name"] == "ANC in Marindi and Carrowen, Solmara"
    assert after["organisationUnits"] == [{"id": new}, {"id": "ImspTQPwCqd"}]
    assert after["filter"] == f"ou:{new};LEVEL-3" and after["url"] == before["url"]
    assert s.swap({"name": "Body weight. Boys. Kono"})["name"].startswith(
        "Body weight. Boys. "
    )


def test_a_short_facility_name_is_swapped_and_none_is_left():
    s = swap.Swapper(swap.mapping())
    after = s.swap({"name": "Narratives Ngelehun Oct 2014"})
    assert after["name"] == "Narratives Varen Orchard Oct 2014"
    reused = swap.MAPPING.parents[1] / "metadata/reused.json"
    assert "Ngelehun" not in reused.read_text(encoding="utf-8")
