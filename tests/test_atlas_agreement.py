"""Check that the demo tells the same story as the atlas."""

import json
from collections import Counter, defaultdict
from datetime import date

import pytest

from solmara_dhis2 import (
    additions,
    admissions,
    atlas,
    dashboards,
    figures,
    package,
    records,
    simulate,
    world,
)
from solmara_dhis2.hierarchy import facility_id
from solmara_dhis2.uid import uid


@pytest.fixture(scope="module")
def metadata():
    return package.build()


def test_midwives_can_attend_the_births():
    midwives = {
        r["facilityId"]: int(r["midwives"])
        for r in atlas.table("data/health/staffing.csv")
    }
    births = Counter(
        w.birthplace
        for w in simulate.women()
        if w.birthplace and w.delivered.year == 2025
    )
    for place, number in births.items():
        assert number / midwives[place] < 200, place


def test_hospitals_have_beds_for_their_patients():
    beds = {
        facility_id(r["facilityId"]): int(r["beds"])
        for r in atlas.table("data/health/infrastructure.csv")
    }
    nights = Counter()
    for stay in admissions.events():
        values = {v["dataElement"]: v["value"] for v in stay["dataValues"]}
        left = date.fromisoformat(values[admissions.DISCHARGED])
        if left.year == 2025:
            came = date.fromisoformat(values[admissions.ADMITTED])
            nights[stay["orgUnit"]] += (left - came).days
    for place, total in nights.items():
        assert 0.1 < total / 365 / beds[place] < 0.95, (place, beds[place])


def test_child_deaths_in_hospital_stay_below_all_child_deaths():
    """The atlas expects 427 infant deaths and 546 under five each year."""
    died = Counter()
    for stay in admissions.events():
        values = {v["dataElement"]: v["value"] for v in stay["dataValues"]}
        if (
            values[admissions.MODE] == admissions.DIED
            and values[admissions.DISCHARGED][:4] == "2025"
        ):
            died[min(int(values[admissions.AGE]), 5)] += 1
    assert died[0] < 427 * 0.8
    assert sum(died[a] for a in range(5)) < 546 * 0.8


def test_facility_form_repeats_the_atlas():
    reported = defaultdict(set)
    for v in figures.all_values():
        if v.dataset == additions.ASSESSMENT and v.period == "2026":
            reported[v.element].add(v.facility)
    rows = atlas.table("data/health/infrastructure.csv")
    for element, column, good in (
        (additions.POWER, "reliablePower", "yes"),
        (additions.WATER, "runningWater", "yes"),
        (additions.INTERNET, "connection", "fixed"),
    ):
        assert reported[element] == {r["facilityId"] for r in rows if r[column] == good}


def test_facility_percentages_divide_by_the_facilities_of_the_same_place(metadata):
    """A count of the public group fails in Arnyr and is national for a zone."""
    counted = {
        v.facility: v.value
        for v in figures.all_values()
        if v.element == additions.FACILITIES and v.period == "2026"
    }
    assert counted == dict.fromkeys(world.facilities(), 1)
    basics = [i for i in metadata["indicators"] if i["id"] in dashboards.BASICS]
    assert len(basics) == 3
    for one in basics:
        assert one["denominator"] == f"#{{{additions.FACILITIES}}}"
        # A place where no facility has it shows zero, and not a gap.
        assert additions.FACILITIES in one["numerator"]


def test_the_facility_form_accepts_the_year_still_running(metadata):
    form = next(s for s in metadata["dataSets"] if s["id"] == additions.ASSESSMENT)
    assert form["openFuturePeriods"] >= 1


def test_elvessa_has_an_older_child_and_nela_a_mother():
    lina = next(
        p for p in atlas.table("data/country/people.csv") if p["givenName"] == "Lina"
    )
    elvessa = next(e for e in records.entities() if e["trackedEntity"] == ELVESSA)
    events = elvessa["enrollments"][0]["events"]
    earlier = [e for e in events if e["programStage"] == records.EARLIER_BIRTH]
    assert [e["occurredAt"] for e in earlier] == [lina["birthDate"]]
    links = records.relationships()
    assert {
        (r["from"]["trackedEntity"]["trackedEntity"],
         r["to"]["trackedEntity"]["trackedEntity"])
        for r in links
    } >= {(ELVESSA, uid("person", "NELA"))}  # fmt: skip
    known = {e["trackedEntity"] for e in records.entities()}
    for r in links:
        for side in ("from", "to"):
            assert r[side]["trackedEntity"]["trackedEntity"] in known


ELVESSA = uid("person", "ELVESSA")


def test_the_fiscal_year_starts_in_july(metadata):
    form = next(s for s in metadata["dataSets"] if s["name"] == "Expenditures")
    assert form["periodType"] == "FinancialJuly"


def test_no_saved_chart_follows_the_calendar(metadata):
    """The data ends in November 2026, so a chart of this year would go empty."""
    for kind in ("visualizations", "maps", "eventVisualizations"):
        for saved in metadata[kind]:
            for view in saved.get("mapViews", [saved]):
                assert not any((view.get("relativePeriods") or {}).values())
                text = json.dumps([view.get("periods"), view.get("rawPeriods")])
                assert "THIS_" not in text and "LAST_" not in text, saved["name"]
    names = {v["id"]: v["name"] for v in metadata["maps"]}
    assert names["voX07ulo2Bq"].startswith("ANC: IPT 2 Coverage 2026")


def test_chart_names_say_which_period_they_show(metadata):
    names = [
        saved["name"]
        for kind in ("visualizations", "maps", "eventVisualizations")
        for saved in metadata[kind]
    ]
    assert [n for n in names if package.MOVING_NAME.search(n)] == []


@pytest.mark.parametrize(
    ("periods", "words"),
    [
        (["2026"], "2026"),
        (["2025", "2026"], "2025 and 2026"),
        (["2024", "2025", "2026"], "2024 to 2026"),
        (["202611"], "November 2026"),
        (["202606", "202607", "202611"], "June 2026 to November 2026"),
        (["2025Q4", "2026Q3"], "October 2025 to September 2026"),
        (["2026Q3"], "July 2026 to September 2026"),
        (["2026S1"], "January 2026 to June 2026"),
        (["2025July", "2026July"], "July 2025 to June 2027"),
        (["2026W2"], "5 January 2026 to 11 January 2026"),
        (["2025Oct"], "October 2025 to September 2026"),
        (["20261117", "20261130"], "17 November 2026 to 30 November 2026"),
    ],
)
def test_periods_in_words(periods, words):
    assert package.in_words(periods) == words
