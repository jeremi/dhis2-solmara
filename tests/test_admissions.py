"""Hospital stays: who, where, how long and how they ended."""

from collections import Counter, defaultdict
from datetime import date

import pytest

from solmara_dhis2 import admissions, assumptions, package, simulate, world
from solmara_dhis2.hierarchy import facility_id


@pytest.fixture(scope="module")
def stays():
    return [
        {"orgUnit": e["orgUnit"], "event": e["event"], "day": e["occurredAt"]}
        | {v["dataElement"]: v["value"] for v in e["dataValues"]}
        for e in admissions.events()
    ]


def test_stays_are_complete_and_dated(stays):
    assert len({s["event"] for s in stays}) == len(stays)
    for s in stays:
        first = date.fromisoformat(s[admissions.ADMITTED])
        last = date.fromisoformat(s[admissions.DISCHARGED])
        assert 1 <= (last - first).days <= 90
        assert "2025-01-01" <= s["day"] == last.isoformat() <= "2026-11-30"


def test_codes_and_answers_exist_in_the_form(stays):
    metadata = package.build()
    codes = defaultdict(set)
    for option in metadata["options"]:
        if "optionSet" in option:
            codes[option["optionSet"]["id"]].add(option["code"])
    sets = {
        e["id"]: e["optionSet"]["id"]
        for e in metadata["dataElements"]
        if e.get("optionSet")
    }
    for field in (admissions.SEX, admissions.MODE, admissions.DIAGNOSIS):
        assert {s[field] for s in stays} <= codes[sets[field]]


def test_only_places_with_beds_admit(stays):
    beds = {facility_id(k) for k in admissions.wards()}
    assert {s["orgUnit"] for s in stays} <= beds
    programme = next(
        p for p in package.build()["programs"] if p["id"] == admissions.PROGRAMME
    )
    assert {u["id"] for u in programme["organisationUnits"]} == beds


def test_each_birth_in_a_facility_is_one_stay(stays):
    births = {admissions.NORMAL_BIRTH, admissions.CAESAREAN}
    found = Counter(
        (s["orgUnit"], s[admissions.ADMITTED])
        for s in stays
        if s[admissions.DIAGNOSIS] in births
        and "2025-01-01" <= s[admissions.ADMITTED] <= "2026-10-31"
    )
    expected = Counter(
        (facility_id(w.birthplace), w.delivered.isoformat())
        for w in simulate.women()
        if w.birthplace and date(2025, 1, 1) <= w.delivered <= date(2026, 10, 31)
    )
    assert found == expected


def test_bodies_fit_their_age(stays):
    masses = defaultdict(list)
    for s in stays:
        age, weight = int(s[admissions.AGE]), int(s[admissions.WEIGHT])
        height = int(s[admissions.HEIGHT])
        low, high = (1, 13) if age == 0 else (4, 32) if age < 5 else (9, 130)
        assert low <= weight <= high, s
        assert (35 if age == 0 else 60) <= height <= 195, s
        masses[age >= 18].append(weight / (height / 100) ** 2)
    adults = masses[True]
    assert 22 < sum(adults) / len(adults) < 28


def test_men_are_never_pregnant(stays):
    for s in stays:
        if s[admissions.SEX] == "Male":
            assert admissions.PREGNANT not in s
        if s[admissions.DIAGNOSIS].startswith("O"):
            assert s[admissions.PREGNANT] == "true"


def test_most_patients_go_home(stays):
    ends = Counter(s[admissions.MODE] for s in stays)
    assert ends[admissions.WENT_HOME] / len(stays) > 0.85
    assert 0.01 < ends[admissions.DIED] / len(stays) < 0.06
    assert ends[admissions.TRANSFERRED] and ends[admissions.LEFT]


def test_every_condition_and_hospital_appears(stays):
    listed = {r["code"] for r in assumptions.table("admissions")}
    assert {s[admissions.DIAGNOSIS] for s in stays} == listed
    hospitals = {
        facility_id(f.id) for f in world.facilities().values() if f.is_hospital
    }
    assert hospitals <= {s["orgUnit"] for s in stays}


def test_the_mother_and_child_hospital_admits_no_other_adults(stays):
    place = facility_id(admissions.MOTHER_AND_CHILD)
    for s in stays:
        adult = int(s[admissions.AGE]) >= 15
        if s["orgUnit"] == place and adult:
            assert s[admissions.DIAGNOSIS].startswith("O")


def test_reused_indicators_measure_what_their_names_say():
    found = {i["id"]: i for i in package.build()["programIndicators"]}
    assert found["Kswd1r4qWLh"]["filter"].endswith("== 10")  # Boys at 10 years.
    assert admissions.HEIGHT in found["ToQVD4irW3Q"]["expression"]
    for key in ("ToQVD4irW3Q", "Y7hKDSuqEtH", "hlPt8H4bUOQ"):
        assert found[key]["filter"].endswith("< 5")


def test_low_birth_weight_is_low(stays):
    for s in stays:
        if s[admissions.DIAGNOSIS] == "P071":
            assert int(s[admissions.WEIGHT]) == 2
