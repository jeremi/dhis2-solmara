"""Monthly figures, weekly reports and stock, with one test for each story pattern."""

from collections import Counter, defaultdict
from datetime import date

import pytest

from solmara_dhis2 import additions, figures, package, simulate, world

FIXED = "pq2XI5kz2BY"
ANC1, MEASLES = "fbfJHSPpUQD", "YtbsuPPo010"


@pytest.fixture(scope="module")
def monthly():
    """Reported values by data element, month and facility."""
    result = defaultdict(int)
    for v in figures.monthly_values():
        result[v.element, v.period, v.facility] += v.value
    return result


@pytest.fixture(scope="module")
def reports():
    return figures.reports()


def test_reported_figures_equal_the_records(monthly, reports):
    first, measles = Counter(), Counter()
    for w in simulate.women():
        for v in w.visits:
            first[v.day.strftime("%Y%m"), w.clinic] += v.number == 1
        for d in w.child.doses:
            measles[d.day.strftime("%Y%m"), d.facility] += d.vaccine == "measles-1"
    for d in simulate.casimo().doses:
        measles[d.day.strftime("%Y%m"), d.facility] += 1
    first["202509", simulate.ODRENA] = 130  # The typing error is only in the report.
    for element, counts in ((ANC1, first), (MEASLES, measles)):
        for (month, facility), n in counts.items():
            sent = (facility, month) in reports
            assert monthly[element, month, facility] == (n if sent else 0)


def test_reporting_follows_the_assumptions(reports):
    everything = len(world.facilities()) * len(figures.MONTHS)
    assert 0.90 < len(reports) / everything < 0.99
    late = sum(r.sent > r.due for r in reports.values()) / len(reports)
    assert 0.04 < late < 0.15


def test_storm_makes_facilities_late_and_only_a_few_are_closed(reports):
    def on_time(districts, month):
        keys = [k for k, f in world.facilities().items() if f.district in districts]
        sent = [reports.get((k, month)) for k in keys]
        return sum(bool(r) and r.sent <= r.due for r in sent) / len(keys)

    hit = figures.STORM_DISTRICTS
    rest = {f.district for f in world.facilities().values()} - hit
    assert 0.5 < on_time(hit, "202502") < 0.7
    for district in hit:  # Each of the five must look hit on the map.
        assert 0.5 < on_time({district}, "202502") < 0.7, district
    worst = max(on_time({d}, "202502") for d in hit)
    assert worst < min(on_time({d}, "202502") for d in rest)
    assert on_time(rest, "202502") > 0.8 and on_time(hit, "202408") > 0.75
    silent = {
        k
        for k, f in world.facilities().items()
        if f.district in hit and (k, "202502") not in reports
    }
    assert silent == figures.STORM_CLOSED and 3 <= len(silent) <= 8


def test_closed_facilities_send_nothing_and_have_no_records():
    closed = [world.facilities()[k] for k in figures.STORM_CLOSED]
    assert all(f.commune != world.PYR_COMMUNE for f in closed)
    for f in closed:
        assert (f.id, "2025W7") not in figures.malaria_weeks()
        assert (f.id, "2025W20") in figures.malaria_weeks()


def test_typing_error_stands_out_only_in_odrena(monthly):
    assert monthly[ANC1, "202509", simulate.ODRENA] == 130
    others = [
        monthly[ANC1, m, simulate.ODRENA] for m in figures.MONTHS if m != "202509"
    ]
    assert max(others) < 30
    marindi = [k for k, f in world.facilities().items() if f.district == "XS-0202"]
    total = {m: sum(monthly[ANC1, m, k] for k in marindi) for m in figures.MONTHS}
    assert max(total, key=total.get) == "202509"


def test_only_talmera_crosses_the_malaria_alert():
    commune, district = defaultdict(int), defaultdict(int)
    for (facility, week), cases in figures.malaria_weeks().items():
        f = world.facilities()[facility]
        commune[f.commune, week] += cases
        district[f.district, week] += cases
    residents = defaultdict(int)
    for shares in world.catchment_shares().values():
        for facility, n in shares.items():
            residents[world.facilities()[facility].commune] += n
            residents[world.facilities()[facility].district] += n

    def above(counts):
        return {
            key
            for key, n in counts.items()
            if n >= 5 and 1000 * n / residents[key[0]] >= 2
        }

    weeks = {"2026W11", "2026W12", "2026W13", "2026W14"}
    assert above(commune) == {("XS-020203", w) for w in weeks}
    # The district line rises too. The commune view must be what explains it.
    peak = district["XS-0202", "2026W13"]
    usual = max(
        n for (d, w), n in district.items() if d == "XS-0202" and w[:4] != "2026"
    )
    assert peak > 1.5 * usual
    assert peak - commune["XS-020203", "2026W13"] < 1.1 * usual


def test_fenyr_stock_gives_the_warning_in_october():
    stock = figures.stock()
    level = figures.reorder_level(simulate.FENYR)
    end = {m: s.end for (k, m), s in stock.items() if k == simulate.FENYR}
    assert end["202508"] < level < end["202508"] + 10  # An order arrives in time.
    assert end["202509"] > level > end["202510"] > end["202511"] > end["202512"] == 0
    assert end["202601"] == end["202602"] == 0 < end["202603"]
    assert min(n for m, n in end.items() if m > "202603") > 0


def test_an_empty_fridge_is_reported_as_zero():
    values = {(v.element, v.period, v.facility): v.value for v in figures.all_values()}
    for month in ("202601", "202602"):
        assert values[MEASLES, month, simulate.FENYR] == 0
        assert values["vEAo4KwsAzl", month, simulate.FENYR] == 0
    significant = {
        e["id"] for e in package.reused()["dataElements"] if e["zeroIsSignificant"]
    }
    assert {MEASLES, "vEAo4KwsAzl", figures.MALARIA} <= significant


def test_stock_always_adds_up(monthly):
    previous = {}
    for (facility, month), s in sorted(figures.stock().items()):
        assert s.end == s.start + s.received - s.dispensed - s.discarded >= 0
        assert min(s.start, s.received, s.dispensed, s.discarded) >= 0
        assert s.start == previous.get(facility, s.start)
        previous[facility] = s.end
        if (facility, month) in figures.reports():
            assert s.dispensed == monthly[MEASLES, month, facility]


def test_population_adds_up_to_the_country():
    total = Counter()
    for v in figures.population_values():
        total[v.element, v.period] += v.value
    assert total["WUg3MYWQ7pt", "2026"] == 1_318_200
    assert 23_728 < total["h0xKKjijTdI", "2026"] < 26_000


def test_values_are_whole_and_within_the_period():
    for v in figures.all_values():
        if v.dataset == additions.ASSESSMENT:
            assert v.value == "true"
        else:
            assert isinstance(v.value, int) and v.value >= 0
        assert v.period[:4] in {"2024", "2025", "2026"}
    assert figures.MONTHS[0] == "202401" and figures.MONTHS[-1] == "202611"
    typed = figures.reports()[simulate.ODRENA, "202509"]
    assert typed.sent == date(2025, 10, 7)
    assert max(r.sent for r in figures.reports().values()) <= date(2026, 12, 20)
