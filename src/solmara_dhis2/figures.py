"""Routine figures for all facilities, counted from the simulated women and children.

Usage: python -m solmara_dhis2.figures build
"""

import json
import sys
from calendar import monthrange
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from math import ceil
from pathlib import Path

from solmara_dhis2 import additions, atlas, simulate, world
from solmara_dhis2.hierarchy import facility_id
from solmara_dhis2.world import rng

DAY = timedelta(days=1)
DEFAULT = "HllvX50cXC0"
FIXED, OUTREACH = "pq2XI5kz2BY", "PT59n8BQbqM"
# (outreach, older than one year) to the category option combination.
AGE_AND_PLACE = {
    (False, False): "Prlt0C1RF0s",
    (False, True): "psbwp3CQEhs",
    (True, False): "V6L425pT3A0",
    (True, True): "hEFKSsPV5et",
}
CHILD_HEALTH, REPRODUCTIVE = "BfMAe6Itzgt", "QX4ZTUbOt3a"
MORBIDITY = "eZDhcZi6FLP"
POPULATION, STOCK = "aLpVgfXiz0f", "TuL8IOPzpHh"
WEEKLY, STAFFING = "Nyh6laLdBEJ", "N4fIX1HL3TQ"
# Demo data elements that count visits and doses.
ANTENATAL = {1: "fbfJHSPpUQD", 2: "cYeuwXTCPkU", 3: "Jtf34kNZhzP", 4: "hfdmMSPBgLG"}
DOSES = {
    "bcg": ("s46m5MS0hxu", "x3Do5e7g4Qo"),  # Oral polio is given with each of these.
    "penta-1": ("fClA2Erf6IO", "pikOziyCXbM"),
    "penta-2": ("I78gJm4KBo7", "O05mAByOgAv"),
    "penta-3": ("n6aMJNLdvep", "vI2csg55S9C"),
    "measles-1": ("YtbsuPPo010",),
    "measles-2": ("YtbsuPPo010",),
}
FULLY_IMMUNISED = "UOlfIjgN8X6"
LIVE_BIRTHS = "gQNFkFkObU8"
AT_FACILITY, AT_HOME = "Tzg8I9KyEwd", "CYHGl18lR0W"  # Midwife. Trained attendant.
MALARIA, MIDWIVES, ON_SALARY = "vq2qO3eTrNi", "OKj6vV8hmTP", "DOC7emLzyRi"

MONTHS = [f"{y}{m:02}" for y in world.YEARS for m in range(1, 13)][:-1]
RAINY = {11, 12, 1, 2, 3, 4}

# Story SCN-35. The cyclone of 11 February 2025 crossed these five districts.
STORM_DISTRICTS = {"XS-0402", "XS-0401", "XS-0403", "XS-0303", "XS-0302"}
STORM_MONTH, STORM_ON_TIME = "202502", 0.60
STORM_WEEKS = {"2025W7", "2025W8", "2025W9", "2025W10"}
# Story SCN-34. Weekly cases in Talmera around the outbreak of 2026.
TALMERA = "HF-096"
TALMERA_WEEKS = dict(
    zip((f"2026W{n}" for n in range(10, 16)), (6, 11, 19, 24, 17, 9), strict=True)
)
STOCK_DISTRICT = "XS-0103"
STORY_FACILITIES = {
    "HC-001", "HF-002", "HF-012", "HF-055", "HF-085", "HF-096",
}  # fmt: skip


@dataclass(frozen=True)
class Value:
    dataset: str
    element: str
    combo: str
    period: str
    facility: str
    value: int | str  # A ticked box is the word true.


@dataclass(frozen=True)
class Report:
    due: date
    sent: date


@dataclass(frozen=True)
class Case:
    """One person with confirmed malaria."""

    facility: str
    week: str
    number: int
    age: int
    day: date
    sex: str
    random: object  # The rest of this person's draws, such as the home.


@dataclass(frozen=True)
class Stock:
    start: int
    received: int
    dispensed: int
    discarded: int
    end: int


def month_end(month):
    year, number = int(month[:4]), int(month[4:])
    return date(year, number, monthrange(year, number)[1])


def storm_closed():
    """Five small coastal facilities that the cyclone damaged."""
    coast = [
        f.id
        for f in world.facilities().values()
        if f.district in STORM_DISTRICTS
        and f.level == "nursing-station"
        and f.zone in {"coastal-fishing", "outer-island"}
        and f.id not in STORY_FACILITIES
        and f.commune != world.PYR_COMMUNE  # Its care records stay complete.
    ]
    return frozenset(rng("storm", "closed").sample(sorted(coast), 5))


STORM_CLOSED = storm_closed()


def storm_on_time():
    """The facilities that still reported on time, the same share in each district."""
    result = set()
    for district in STORM_DISTRICTS:
        local = [f.id for f in world.facilities().values() if f.district == district]
        open_ones = [k for k in sorted(local) if k not in STORM_CLOSED]
        number = round(len(local) * STORM_ON_TIME)
        result |= set(rng("storm", district).sample(open_ones, number))
    return result


@cache
def reports():
    """Monthly reports that arrived, by facility and month. Due 10 days after."""
    rates = {
        (r["zone"], r["season"]): (
            int(r["onTimePercent"]) / 100,
            int(r["latePercent"]) / 100,
        )
        for r in atlas.table("data/health/reporting.csv")
    }
    result = {}
    still_on_time = storm_on_time()
    for facility in world.facilities().values():
        for month in MONTHS:
            random = rng("report", facility.id, month)
            season = "rainy" if int(month[4:]) in RAINY else "dry"
            on_time, late = rates[facility.zone, season]
            storm = month == STORM_MONTH and facility.district in STORM_DISTRICTS
            if storm:
                on_time, late = (1, 0) if facility.id in still_on_time else (0, 1)
            due = month_end(month) + 10 * DAY
            luck = random.random()
            if storm and facility.id in STORM_CLOSED:
                continue
            if luck < on_time or (facility.id in STORY_FACILITIES and not storm):
                sent = month_end(month) + random.randint(2, 10) * DAY
            elif luck < on_time + late:
                wait = random.randint(4, 40) if storm else random.randint(1, 10)
                sent = due + wait * DAY
            else:
                continue
            if (facility.id, month) == simulate.TYPING_ERROR[:2]:
                sent = date(2025, 10, 7)
            result[facility.id, month] = Report(due, sent)
    return result


def dose_values():
    """(element, combo, day, facility) for each dose and each completed course."""
    for child in [w.child for w in simulate.women()] + [simulate.casimo()]:
        for dose in child.doses:
            older = (dose.day - child.born).days >= 365
            combo = AGE_AND_PLACE[dose.outreach, older]
            for element in DOSES[dose.vaccine]:
                yield element, combo, dose.day, dose.facility
        if child.completed:
            combo = AGE_AND_PLACE[False, (child.completed - child.born).days >= 365]
            yield FULLY_IMMUNISED, combo, child.completed, child.clinic


@cache
def monthly_values():
    counts = Counter()

    def add(dataset, element, combo, day, facility):
        counts[dataset, element, combo, day.strftime("%Y%m"), facility] += 1

    for element, combo, day, facility in dose_values():
        add(CHILD_HEALTH, element, combo, day, facility)
    for woman in simulate.women():
        for visit in woman.visits:
            # The fourth visit is counted once, so coverage cannot pass 100%.
            if visit.number in ANTENATAL:
                add(
                    REPRODUCTIVE,
                    ANTENATAL[visit.number],
                    FIXED,
                    visit.day,
                    woman.clinic,
                )
        if world.START <= woman.delivered <= world.END:
            combo = AT_FACILITY if woman.birthplace else AT_HOME
            place = woman.birthplace or woman.clinic
            add(REPRODUCTIVE, LIVE_BIRTHS, combo, woman.delivered, place)

    facility, month, true, typed = simulate.TYPING_ERROR
    key = (REPRODUCTIVE, ANTENATAL[1], FIXED, month, facility)
    assert counts[key] == true
    counts[key] = typed
    # A clinic that gave no measles vaccine reports zero. Leaving it out would look
    # like a missing report.
    for facility, month in reports():
        if world.facilities()[facility].vaccines_at == facility:
            combo = AGE_AND_PLACE[False, False]
            counts[CHILD_HEALTH, DOSES["measles-1"][0], combo, month, facility] += 0
    return [
        Value(*key, n)
        for key, n in sorted(counts.items())
        if (key[4], key[3]) in reports()
    ]


@cache
def population_values():
    young, women = world.age_groups()
    values = Counter()
    for commune, shares in world.catchment_shares().items():
        latest = int(world.population()[commune, 2026]["residents"])
        for year in world.YEARS:
            row = world.population()[commune, year]
            residents, births = int(row["residents"]), int(row["estimatedBirths"])
            for element, total in (
                ("WUg3MYWQ7pt", residents),
                ("DTtCy7Nx5jH", round(young[commune] * residents / latest)),
                ("vg6pdjObxsm", round(women[commune] * residents / latest)),
                ("h0xKKjijTdI", round(births * 1.05)),
                ("DTVRnCGamkV", round(births * 0.985)),
            ):
                for facility, n in world.split(total, shares).items():
                    values[element, str(year), facility] += n
    return [
        Value(POPULATION, element, DEFAULT, year, facility, n)
        for (element, year, facility), n in sorted(values.items())
    ]


def weeks():
    day = date(2024, 1, 1)
    while day + 6 * DAY <= world.END:
        year, number, _ = day.isocalendar()
        yield f"{year}W{number}", day
        day += 7 * DAY


@cache
def malaria_weeks():
    """Confirmed malaria cases by facility and week. Only first-line facilities."""
    rates = {
        r["zone"]: float(r["casesPer1000"])
        for r in atlas.table("data/health/condition-rates.csv")
        if r["conditionId"] == "malaria"
    }
    season = {
        int(r["month"]): float(r["factor"])
        for r in atlas.table("data/health/seasonality.csv")
        if r["conditionId"] == "malaria"
    }
    cases = {}
    for facility in world.facilities().values():
        if facility.is_hospital:
            continue
        for week, monday in weeks():
            if facility.id in STORM_CLOSED and week in STORM_WEEKS:
                continue
            mean = facility.residents * rates[facility.zone] / 1000 / 52
            random = rng("malaria", facility.id, week)
            cases[facility.id, week] = world.poisson(
                random, mean * season[(monday + 3 * DAY).month]
            )
            if facility.id == TALMERA and week in TALMERA_WEEKS:
                cases[facility.id, week] = TALMERA_WEEKS[week]
    return cases


def malaria_people(facilities=None):
    """The person behind each case of the weekly reports."""
    monday = dict(weeks())
    for (facility, week), count in sorted(malaria_weeks().items()):
        if facilities is not None and facility not in facilities:
            continue
        for number in range(count):
            random = rng("case", facility, week, number)
            under_five = random.random() < 0.25
            age = (
                random.randint(0, 4)
                if under_five
                else int(random.triangular(5, 75, 15))
            )
            day = monday[week] + random.randint(0, 6) * DAY
            sex = random.choice(("Male", "Female"))
            yield Case(facility, week, number, age, day, sex, random)


def supply(zone):
    return next(
        r for r in atlas.table("data/health/vaccine-supply.csv") if r["zone"] == zone
    )


@cache
def measles_given():
    return Counter(
        (d.facility, d.day.strftime("%Y%m"))
        for w in simulate.women()
        for d in w.child.doses
        if d.vaccine == "measles-1"
    )


def reorder_level(facility):
    """Weeks of cover at the usual use, counting doses lost from opened vials."""
    zone = world.facilities()[facility].zone
    year = sum(measles_given()[facility, m] for m in MONTHS if m[:4] == "2025")
    return ceil(year * 1.7 / 52 * int(supply(zone)["reorderAtWeeks"]))


# Story SCN-36. Deliveries to Fenyr, and doses lost so that December ends at zero.
FENYR_DELIVERIES = {
    "202501": 30, "202505": 20, "202509": 10,
    "202603": 40, "202606": 30, "202609": 20,
}  # fmt: skip


@cache
def stock():
    """Monthly measles vaccine stock in the highland district of Brenholm."""
    result = {}
    for facility in world.facilities().values():
        if facility.district != STOCK_DISTRICT or facility.vaccines_at != facility.id:
            continue
        level = reorder_level(facility.id)
        full = int(supply(facility.zone)["fullStockWeeks"])
        full = level * full / int(supply(facility.zone)["reorderAtWeeks"])
        balance = 10 if facility.id == simulate.FENYR else round(full / 2)
        for month in MONTHS[12:]:
            given = measles_given()[facility.id, month]
            random = rng("stock", facility.id, month)
            if facility.id == simulate.FENYR:
                received = FENYR_DELIVERIES.get(month, 0)
            else:
                need = max(0, full - balance) if balance <= level + given * 1.7 else 0
                received = -int(-max(need, given * 2 - balance, 0) // 10) * 10
            lost = min(
                balance + received - given, round(given * random.uniform(0.5, 0.9))
            )
            if facility.id == simulate.FENYR and month == "202512":
                lost = balance + received - given
            end = balance + received - given - lost
            result[facility.id, month] = Stock(balance, received, given, lost, end)
            balance = end
    return result


def stock_values():
    for (facility, month), s in stock().items():
        for element, combo, n in (
            ("vEAo4KwsAzl", DEFAULT, s.start),
            ("XNrjXqZrHD8", DEFAULT, s.received),
            ("lVknokmR4Ip", DEFAULT, s.dispensed),
            ("FvKdfA2SuWI", "fsFN9T4ck3E", s.discarded),
        ):
            yield Value(STOCK, element, combo, month, facility, n)


def staffing_values():
    for r in atlas.table("data/health/staffing.csv"):
        if r["facilityId"] in world.facilities():
            for period in (
                "2024S1",
                "2024S2",
                "2025S1",
                "2025S2",
                "2026S1",
            ):  # The second half of 2026 is not over.
                yield Value(
                    STAFFING,
                    MIDWIVES,
                    ON_SALARY,
                    period,
                    r["facilityId"],
                    int(r["midwives"]),
                )


@cache
def all_values():
    # Imported here because clinic counts the women and cases of this module.
    from solmara_dhis2 import clinic

    weekly = [
        Value(WEEKLY, MALARIA, DEFAULT, week, facility, n)
        for (facility, week), n in malaria_weeks().items()
    ]
    return [
        *monthly_values(),
        *clinic.values(),
        *population_values(),
        *weekly,
        *stock_values(),
        *staffing_values(),
        *(
            Value(additions.PLANNING, element, DEFAULT, year, facility, n)
            for element, year, facility, n in additions.planning_values()
        ),
        *(
            Value(dataset, element, DEFAULT, year, facility, n)
            for dataset, element, year, facility, n in additions.infrastructure_values()
        ),
    ]


def completions():
    for (facility, month), report in sorted(reports().items()):
        forms = [CHILD_HEALTH, REPRODUCTIVE]
        if not world.facilities()[facility].is_hospital:
            forms.append(MORBIDITY)
        for dataset in forms:
            yield {
                "dataSet": dataset,
                "period": month,
                "organisationUnit": facility_id(facility),
                "attributeOptionCombo": DEFAULT,
                "date": report.sent.isoformat(),
                "completed": True,
            }


def write(folder):
    values = [
        {
            "dataElement": v.element,
            "period": v.period,
            "orgUnit": facility_id(v.facility),
            "categoryOptionCombo": v.combo,
            "attributeOptionCombo": DEFAULT,
            "value": str(v.value),
        }
        for v in all_values()
    ]
    for name, content in (
        ("values.json", {"dataValues": values}),
        ("completions.json", {"completeDataSetRegistrations": list(completions())}),
    ):
        (folder / name).write_text(json.dumps(content), encoding="utf-8")
    by_dataset = defaultdict(int)
    for v in all_values():
        by_dataset[v.dataset] += 1
    print(dict(by_dataset), len(values))


if __name__ == "__main__":
    write(Path(sys.argv[1]))
