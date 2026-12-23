import itertools
from collections import Counter
from datetime import date

import pytest

from solmara_dhis2 import simulate, world


@pytest.fixture(scope="module")
def women():
    return simulate.women()


def test_births_match_the_published_estimates(women):
    births = Counter(w.child.born.year for w in women)
    for year in world.YEARS:
        assert births[year] == int(world.population()["XS", year]["estimatedBirths"])


def test_national_coverage_is_close_to_the_assumptions(women):
    year = [w for w in women if w.child.born.year == 2025]
    facility = sum(bool(w.birthplace) for w in year) / len(year)
    registered = 21402 / 23728
    assert 0.80 < facility < registered
    penta = sum(any(d.vaccine == "penta-3" for d in w.child.doses) for w in year)
    first = sum(any(d.vaccine == "penta-1" for d in w.child.doses) for w in year)
    assert 0.80 < penta / len(year) < first / len(year) < 0.97


def test_care_happens_in_a_possible_order(women):
    for w in women:
        days = [v.day for v in w.visits]
        assert days == sorted(days) and len(set(days)) == len(days), w.key
        assert all(w.last_period < d < w.delivered for d in days), w.key
        doses = {d.vaccine: d for d in w.child.doses}
        assert len(doses) == len(w.child.doses)
        series = [doses[k].day for k in ("penta-1", "penta-2", "penta-3") if k in doses]
        if series:
            assert "penta-1" in doses or w.child.born < date(2024, 1, 1), w.key
            assert all((b - a).days >= 28 for a, b in itertools.pairwise(series))
        if "penta-1" in doses:
            assert (doses["penta-1"].day - w.child.born).days >= 42
        if "measles-1" in doses:
            assert (doses["measles-1"].day - w.child.born).days >= 270


def test_no_made_up_patient_shares_a_full_name_with_a_known_person(women):
    known = world.names()[2]
    for w in women:
        if w.key != "ELVESSA":
            assert (w.given, w.family) not in known
            assert (w.child.given, w.child.family) not in known


def test_odrena_saw_thirteen_women_in_september_2025(women):
    group = [w for w in women if w.clinic == simulate.ODRENA]
    assert simulate.first_visits(group, "202509") == 13


def test_fenyr_gives_no_measles_vaccine_while_the_fridge_is_empty(women):
    first, last = simulate.FENYR_EMPTY
    days = [
        d.day
        for w in women
        for d in w.child.doses
        if d.facility == simulate.FENYR and d.vaccine.startswith("measles")
    ]
    assert not [d for d in days if first <= d <= last]
    # About 93 births a year and half of them vaccinated is 3 to 4 doses a month.
    before = Counter(d.month for d in days if date(2025, 9, 1) <= d < first)
    assert all(before[month] >= 1 for month in (9, 10, 11, 12))
    april = sum(date(2026, 4, 1) <= d <= date(2026, 4, 30) for d in days)
    assert april >= 2 * max(before.values())


def test_the_first_months_are_as_complete_as_later_ones(women):
    """People already in care on 1 January 2024 must be neither lost nor recounted."""

    def by_month(days):
        months = Counter(d.strftime("%Y%m") for d in days)
        usual = sum(months[f"2025{m:02}"] for m in range(1, 13)) / 12
        for key in ("202401", "202402", "202403", "202610", "202611"):
            assert 0.85 < months[key] / usual < 1.15, (key, months[key], usual)

    by_month(v.day for w in women for v in w.visits if v.number == 1)
    by_month(v.day for w in women for v in w.visits)
    by_month(w.child.completed for w in women if w.child.completed)
    for vaccine in ("bcg", "penta-1", "penta-3", "measles-1"):
        by_month(d.day for w in women for d in w.child.doses if d.vaccine == vaccine)


def test_pyr_falls_behind_then_partly_recovers(women):
    pyr = [
        w for w in women if world.facilities()[w.clinic].commune == world.PYR_COMMUNE
    ]
    monthly = Counter(
        d.day.strftime("%Y%m") for w in pyr for d in w.child.doses if d.vaccine != "bcg"
    )
    usual = sum(monthly[f"2025{m:02}"] for m in range(1, 13)) / 12
    assert monthly["202602"] < usual / 2 and monthly["202603"] < usual / 2
    assert monthly["202604"] > usual
    waiting = [w.child for w in pyr if w.child.due]
    assert 10 <= len(waiting) <= 80


def test_only_hospitals_do_caesareans(women):
    operated = [w for w in women if w.caesarean]
    assert all(world.facilities()[w.birthplace].is_hospital for w in operated)
    hospital = [w for w in women if w.birthplace]
    assert 0.05 < len(operated) / len(hospital) < 0.15


def test_births_use_the_delivery_room_of_the_commune_or_a_hospital():
    f = world.facilities()
    assert f["HF-007"].births_at == "HF-146"  # Same town. Velcor is 70 km away.
    assert f["HF-010"].births_at == "HF-003"  # Brenholm has no hospital.
    hospitals = {o.district for o in f.values() if o.is_hospital}
    for one in f.values():
        room = f[one.births_at]
        assert room.is_hospital or room.commune == one.commune
        if room.is_hospital and one.district in hospitals:
            assert room.district == one.district


def test_a_child_with_a_missed_dose_has_no_later_one(women):
    for w in women:
        for _, day in w.child.due:
            assert all(d.day < day for d in w.child.doses), w.key


def test_nela(women):
    nela = next(w for w in women if w.key == "ELVESSA").child
    assert min(d.day for d in nela.doses) == nela.born == date(2026, 3, 12)
    assert nela.doses[1].day == date(2026, 4, 23)
