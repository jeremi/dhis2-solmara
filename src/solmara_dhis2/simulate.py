"""Simulate every pregnancy and child in Solmara from January 2024.

Each woman and child is one record. Monthly figures are counts of these records,
so the two always agree. The stories change what happens in a few places.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cache

from solmara_dhis2 import world
from solmara_dhis2.world import END, PYR_COMMUNE, START, rng

DAY = timedelta(days=1)
FENYR, ODRENA, PYR = "HF-055", "HF-085", "HF-012"
# Story SCN-36: the last measles vaccine is used on 31 December.
FENYR_EMPTY = (date(2026, 1, 1), date(2026, 3, 24))
# Story SCN-33: supply crossings to Pyr fail until the outreach visit.
FERRY_STOPPED = (date(2026, 1, 10), date(2026, 4, 20))
OUTREACH_DAY = date(2026, 4, 21)
# Story SCN-37: the paper form says 13 and the screen says 130.
TYPING_ERROR = (ODRENA, "202509", 13, 130)


@dataclass
class Dose:
    vaccine: str  # bcg, penta-1, penta-2, penta-3, measles-1 or measles-2
    day: date
    facility: str
    outreach: bool = False


@dataclass
class Child:
    key: str
    given: str
    family: str
    sex: str
    born: date
    birthplace: str  # A facility id, or empty for a birth at home.
    grams: int
    apgar: int
    clinic: str
    doses: list = field(default_factory=list)
    due: list = field(default_factory=list)  # Missed doses still wanted.
    registration: str = ""
    mother: str = ""
    abroad: bool = False
    completed: date | None = None  # All doses given, even some before 2024.


@dataclass
class Visit:
    number: int  # Counted from the first visit, even one before January 2024.
    day: date
    systolic: int
    diastolic: int
    haemoglobin: float


@dataclass
class Woman:
    key: str
    given: str
    family: str
    born: date
    clinic: str
    last_period: date
    visits: list
    delivered: date
    birthplace: str
    caesarean: bool
    child: Child
    earlier_birth: date | None = None


def chance(indicator, zone, year, shift=0.0):
    value = world.coverage()[indicator, zone, min(max(year, 2024), 2026)]
    return min(0.99, max(0.05, value + shift))


def blocked(clinic, vaccine, day):
    commune = world.facilities()[clinic].commune
    if clinic == FENYR and vaccine.startswith("measles"):
        return FENYR_EMPTY[0] <= day <= FENYR_EMPTY[1]
    if commune == PYR_COMMUNE:
        return FERRY_STOPPED[0] <= day <= FERRY_STOPPED[1]
    return False


def give(child, vaccine, day, random):
    """Give a dose, or find out what happened to a child who was turned away."""
    if day > END:
        return None
    outreach = False
    if blocked(child.clinic, vaccine, day):
        if child.clinic == FENYR:
            if random.random() > 0.7:
                return None
            day = FENYR_EMPTY[1] + random.randint(1, 35) * DAY
        elif random.random() < 0.25:
            pass  # A little vaccine was left on the island.
        elif random.random() < 0.6:
            day, outreach = OUTREACH_DAY, True
        else:
            child.due.append((vaccine, day))
            return None
    child.doses.append(Dose(vaccine, day, child.clinic, outreach))
    return day


def vaccinate(child, facility, shift, random):
    zone, year = facility.zone, child.born.year
    if random.random() < chance("bcg", zone, year, shift):
        if child.birthplace:
            child.doses.append(
                Dose("bcg", child.born + random.randint(0, 1) * DAY, child.birthplace)
            )
        else:
            give(child, "bcg", child.born + random.randint(10, 60) * DAY, random)
            if child.due:
                return
    first = chance("penta-1", zone, year, shift)
    if random.random() >= first:
        return
    third = chance("penta-3", zone, year, shift) / first
    luck = random.random()
    wanted = 3 if luck < third else 2 if luck < (1 + third) / 2 else 1
    day = child.born + (42 + int(min(60, random.expovariate(1 / 7)))) * DAY
    for number in range(1, wanted + 1):
        given = give(child, f"penta-{number}", day, random)
        if given is None:
            break
        day = given + (28 + int(min(60, random.expovariate(1 / 6)))) * DAY
    if child.due:
        return  # The family has not come back since.
    if random.random() < chance("measles-1", zone, year, shift) / first:
        day = child.born + (274 + int(min(80, random.expovariate(1 / 14)))) * DAY
        give(child, "measles-1", day, random)


def antenatal(facility, year, last_period, delivered, shift, random):
    first = chance("antenatal-first-visit", facility.zone, year, shift)
    if random.random() >= first:
        return []
    four = chance("antenatal-four-visits", facility.zone, year, shift) / first
    if random.random() < four:
        count = 4 + (random.random() < 0.35)
    else:
        count = random.choices((1, 2, 3), (2, 3, 5))[0]
    start = random.triangular(8, 26 if count < 4 else 20, 13) * 7
    end = min(37.5 * 7, (delivered - last_period).days - 4)
    gap = (end - start) / max(count - 1, 3)
    visits = []
    for number in range(count):
        day = last_period + int(start + number * gap + random.uniform(-4, 4)) * DAY
        systolic = int(random.gauss(112, 10))
        visits.append(
            Visit(
                number + 1,
                day,
                systolic,
                int(systolic * 0.64 + random.gauss(0, 4)),
                round(min(15, max(7.5, random.gauss(11.6, 1.1))), 1),
            )
        )
    return visits


def simulate_facility(facility, salt=0):
    women = []
    shift = rng(facility.id, "quality").gauss(0, 0.025)
    for year in (2023, *world.YEARS, 2027):
        for number in range(1, world.births_by_facility(year).get(facility.id, 0) + 1):
            random = rng(facility.id, year, number, salt)
            born = date(year, 1, 1) + random.randint(0, 364) * DAY
            last_period = born - round(min(294, max(238, random.gauss(278, 9)))) * DAY
            visits = antenatal(facility, year, last_period, born, shift, random)
            in_facility = random.random() < chance(
                "facility-birth", facility.zone, year, shift
            )
            sex = "M" if random.random() < 0.512 else "F"
            mother_given, family = world.person(random, "F")
            age = random.triangular(16, 44, 26)
            grams = int(min(4700, max(1500, random.gauss(3150, 440))) // 10 * 10)
            key = f"{facility.id}-{year}-{number:04}"
            child = Child(
                key=f"C-{key}",
                given=world.person(random, sex, family)[0],
                family=family,
                sex=sex,
                born=born,
                birthplace=facility.births_at if in_facility else "",
                grams=grams,
                apgar=random.choices((10, 9, 8, 7, 5), (20, 50, 20, 7, 3))[0],
                clinic=facility.vaccines_at,
            )
            woman = Woman(
                key=f"W-{key}",
                given=mother_given,
                family=family,
                born=born - int(age * 365.25) * DAY,
                clinic=facility.id,
                last_period=last_period,
                visits=[v for v in visits if START <= v.day <= END],
                delivered=born,
                birthplace=child.birthplace,
                caesarean=random.random() < 0.13
                and bool(child.birthplace)
                and world.facilities()[child.birthplace].is_hospital,
                child=child,
            )
            child.mother = woman.key
            # A child who dies before the first birthday has no later doses.
            died = random.random() < 0.018
            if died:
                last = child.born + int(random.expovariate(1 / 45)) * DAY
            vaccinate(child, facility, shift, random)
            given = {
                d.vaccine: d.day for d in child.doses if not (died and d.day > last)
            }
            if given.keys() >= {"penta-3", "measles-1"}:
                child.completed = max(given["penta-3"], given["measles-1"])
            if child.completed and not START <= child.completed <= END:
                child.completed = None
            child.doses = [
                d for d in child.doses if START <= d.day <= END and d.vaccine in given
            ]
            if died:
                child.due = []
            women.append(woman)
    return women


def elvessa():
    """Elvessa and Nela Corgan. Dates follow the atlas and health timelines."""
    nela = Child(
        key="NELA",
        given="Nela",
        family="Corgan",
        sex="F",
        born=date(2026, 3, 12),
        birthplace="HF-002",
        grams=3240,
        apgar=9,
        clinic="HC-001",
        doses=[
            Dose("bcg", date(2026, 3, 12), "HF-002"),
            Dose("penta-1", date(2026, 4, 23), "HC-001"),
            Dose("penta-2", date(2026, 5, 21), "HC-001"),
            Dose("penta-3", date(2026, 6, 18), "HC-001"),
        ],
        registration="BR-XS-0202-2026-000668",
        mother="ELVESSA",
    )
    return Woman(
        key="ELVESSA",
        given="Elvessa",
        family="Corgan",
        born=date(1996, 5, 14),
        clinic="HC-001",
        last_period=date(2025, 6, 5),
        visits=[
            Visit(1, date(2025, 9, 11), 112, 70, 11.9),
            Visit(2, date(2025, 11, 20), 114, 72, 11.6),
            Visit(3, date(2026, 1, 8), 116, 74, 11.4),
            Visit(4, date(2026, 2, 3), 118, 74, 11.5),
        ],
        delivered=date(2026, 3, 12),
        birthplace="HF-002",
        caesarean=False,
        child=nela,
        earlier_birth=date(2019, 7, 8),  # Lina, P-003 in the atlas.
    )


def casimo():
    """Casimo Peravel, born abroad. The card holds four doses and no measles."""
    return Child(
        key="CASIMO",
        given="Casimo",
        family="Peravel",
        sex="M",
        born=date(2023, 8, 16),
        birthplace="",
        grams=0,
        apgar=0,
        clinic="HC-001",
        doses=[
            Dose("measles-1", date(2026, 2, 17), "HC-001"),
            Dose("measles-2", date(2026, 3, 17), "HC-001"),
        ],
        abroad=True,
    )


def first_visits(women, month):
    return sum(
        v.number == 1 and v.day.strftime("%Y%m") == month
        for w in women
        for v in w.visits
    )


@cache
def women():
    """All pregnancies. The Odrena clinic is drawn so that September 2025 has 13."""
    everyone = []
    for facility in world.facilities().values():
        if facility.is_hospital:
            continue
        for salt in range(200):
            group = simulate_facility(facility, salt)
            if facility.id != ODRENA or first_visits(group, "202509") == 13:
                break
        everyone += group
    # Elvessa is one of the women the estimates already count at her health centre.
    counted = next(
        w for w in everyone if w.clinic == "HC-001" and w.child.born.year == 2026
    )
    everyone[everyone.index(counted)] = elvessa()
    return everyone


@cache
def children():
    """Children with a birth or a dose on record since January 2024."""
    born = [w.child for w in women() if w.child.born <= END]
    return [c for c in born if c.born >= START or c.doses or c.due] + [casimo()]
