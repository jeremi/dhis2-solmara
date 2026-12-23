"""Hospital stays for the inpatient programme, without names.

Each birth in a facility is one stay, taken from the simulated women. Malaria stays
follow the weekly cases. All other stays follow assumptions/admissions.csv.
"""

from collections import defaultdict
from datetime import date, timedelta
from functools import cache

from solmara_dhis2 import assumptions, clinic, figures, simulate, world
from solmara_dhis2.hierarchy import facility_id
from solmara_dhis2.uid import uid
from solmara_dhis2.world import END, rng

PROGRAMME, STAGE = "eBAyeGv0exc", "Zj7UnCAulEk"
SEX, AGE, PREGNANT = "oZg33kd9taw", "qrur9Dvnyt5", "SWfdB5lX0fk"
HEIGHT, WEIGHT = "GieVkTxp4HH", "vV9UWAZohSf"
ADMITTED, DISCHARGED = "eMyVanycQSC", "msodh3rEMJa"
MODE, DIAGNOSIS = "fWIAEtYVEGk", "K6uUAvq500H"
WENT_HOME, DIED, TRANSFERRED, LEFT = "MODDISCH", "MODDIED", "MODTRANS", "MODABSC"
NORMAL_BIRTH, CAESAREAN, MALARIA = "O809", "O829", "B509"
SEVERE_MALNUTRITION = "E43"
FIRST_DAY = date(2025, 1, 1)
DAY = timedelta(days=1)
MALARIA_ADMITTED = 0.05
LEFT_EARLY = 0.02
# The mother and child hospital sends other adults to the general hospital nearby.
MOTHER_AND_CHILD, GENERAL = "HF-214", "HF-213"
BANDS = {
    "from0to4": (0, 4),
    "from5to14": (5, 14),
    "from15to59": (15, 59),
    "from60": (60, 92),
}
# Usual height in cm and weight in kg from one to seventeen years, boys then girls.
HEIGHTS = {
    "Male": (76, 87, 95, 102, 109, 115, 121, 127, 132, 137, 142, 148, 155, 161, 165,
             167, 168),
    "Female": (74, 86, 94, 101, 108, 114, 120, 126, 132, 138, 144, 150, 154, 156, 157,
               157, 158),
}  # fmt: skip
WEIGHTS = {
    "Male": (9.6, 12, 14, 16, 18, 20, 22, 25, 27, 30, 34, 38, 43, 48, 53, 56, 58),
    "Female": (9, 11.5, 13.7, 15.8, 17.8, 20, 22, 25, 28, 31, 36, 40, 45, 48, 50, 52,
               53),
}  # fmt: skip


@cache
def rows():
    return {r["code"]: r for r in assumptions.table("admissions")}


@cache
def hospital_of(facility):
    """The first hospital along the referrals."""
    while not world.facilities()[facility].is_hospital:
        facility = world.facilities()[facility].refers_to
    return facility


def ward(hospital, code, age):
    if hospital == MOTHER_AND_CHILD and age >= 15 and not code.startswith("O"):
        return GENERAL
    return hospital


def wards():
    """Places with beds: the hospitals and the health centres that deliver babies."""
    return {
        f.id
        for f in world.facilities().values()
        if f.is_hospital or "planned-delivery" in f.services
    }


def body(random, sex, age, code, newborn):
    """Whole kilograms and centimetres, as the form asks."""
    if newborn:
        height, weight = random.gauss(49, 1.8), random.gauss(3.0, 0.4)
        if code == "P071":
            height, weight = random.gauss(44, 2), random.gauss(2.0, 0.25)
            weight = min(2.4, max(1.6, weight))
    elif age == 0:
        grown = random.uniform(0.1, 1)
        height = 50 + 25 * grown**0.65 + random.gauss(0, 1.5)
        weight = (3.3 + 6 * grown**0.6) * random.gauss(1, 0.08)
    elif age < 18:
        height = HEIGHTS[sex][age - 1] * random.gauss(1, 0.035)
        usual = WEIGHTS[sex][age - 1] / HEIGHTS[sex][age - 1] ** 2
        weight = usual * height**2 * random.gauss(1, 0.09)
    else:
        height = random.gauss(166, 6.5) if sex == "Male" else random.gauss(155, 6)
        mass = random.gauss(23.6, 3.3) if sex == "Male" else random.gauss(25, 4.2)
        mass = min(42, max(16, mass + (2 if code.startswith("O") else 0)))
        weight = mass * (height / 100) ** 2
    if code == SEVERE_MALNUTRITION:
        weight *= 0.68
    return max(1, round(weight)), round(height)


def outcome(random, row, hospital):
    luck = random.random()
    died = float(row["diedPercent"]) / 100
    if luck < died:
        return DIED
    sent_on = float(row["transferredPercent"]) / 100
    if world.facilities()[hospital].level == "referral-hospital":
        sent_on = 0
    if luck < died + sent_on:
        return TRANSFERRED
    return LEFT if luck < died + sent_on + LEFT_EARLY else WENT_HOME


def stay(key, random, place, code, admitted, sex, age):
    """One event, on the day the patient leaves. None if that is out of range."""
    row = rows()[code]
    mean = float(row["stayDays"])
    days = max(1, round(random.gammavariate(2.5, mean / 2.5)))
    how = outcome(random, row, place)
    if how in {DIED, TRANSFERRED, LEFT}:
        days = max(1, round(days * 0.5))
    left = admitted + days * DAY
    if not FIRST_DAY <= left <= END:
        return None
    birth = code in {NORMAL_BIRTH, CAESAREAN}
    if birth and how == LEFT:
        how = WENT_HOME
    weight, height = body(random, sex, age, code, code.startswith("P"))
    values = {
        SEX: sex,
        AGE: age,
        HEIGHT: height,
        WEIGHT: weight,
        ADMITTED: admitted.isoformat(),
        DISCHARGED: left.isoformat(),
        MODE: how,
        DIAGNOSIS: code,
    }
    if sex == "Female" and 15 <= age <= 49:
        values[PREGNANT] = "true" if code.startswith("O") else "false"
    return {
        "event": uid("event", key),
        "program": PROGRAMME,
        "programStage": STAGE,
        "orgUnit": facility_id(place),
        "occurredAt": left.isoformat(),
        "status": "COMPLETED",
        "completedAt": left.isoformat(),
        "dataValues": [{"dataElement": k, "value": str(v)} for k, v in values.items()],
    }


def patient(random, row):
    """Sex and age. Newborns are zero, and women with a pregnancy are 15 to 44."""
    sex = "Female" if random.random() * 100 < float(row["femalePercent"]) else "Male"
    code = row["code"]
    if code.startswith("P"):
        return sex, 0
    if code.startswith("O"):
        return sex, int(random.triangular(15, 45, 26))
    if code == "J219":
        return sex, int(random.random() < 0.25)
    band = random.choices(list(BANDS), [float(row[b]) for b in BANDS])[0]
    low, high = BANDS[band]
    if band == "from0to4":  # Half of the young children are infants.
        return sex, random.choices(range(5), (45, 25, 14, 9, 7))[0]
    if band == "from60":
        return sex, int(random.triangular(low, high, 64))
    return sex, random.randint(low, high)


def residents():
    """People who are sent to each hospital."""
    total = defaultdict(int)
    for f in world.facilities().values():
        if f.residents:
            total[hospital_of(f.id)] += f.residents
    return total


def by_rate():
    months = ["202412", *(m for m in figures.MONTHS if m >= "202501")]
    for hospital, people in sorted(residents().items()):
        for code, row in rows().items():
            yearly = float(row["per1000"]) * people / 1000
            if not yearly:
                continue
            for month in months:
                random = rng("stays", hospital, code, month)
                first = date(int(month[:4]), int(month[4:]), 1)
                length = (figures.month_end(month) - first).days
                mean = yearly / 12 * clinic.season(row["season"], first.month)
                for number in range(world.poisson(random, mean)):
                    sex, age = patient(random, row)
                    day = first + random.randint(0, length) * DAY
                    key = f"stay/{hospital}/{code}/{month}/{number}"
                    place = ward(hospital, code, age)
                    yield stay(key, random, place, code, day, sex, age)


def births():
    for woman in simulate.women():
        if woman.birthplace and woman.delivered <= END:
            random = rng("birthstay", woman.key)
            code = CAESAREAN if woman.caesarean else NORMAL_BIRTH
            age = (woman.delivered - woman.born).days // 365
            key = f"stay/{woman.key}"
            place, day = woman.birthplace, woman.delivered
            yield stay(key, random, place, code, day, "Female", age)


def malaria():
    for case in figures.malaria_people():
        random = rng("malariastay", case.facility, case.week, case.number)
        if random.random() < MALARIA_ADMITTED:
            place = ward(hospital_of(case.facility), MALARIA, case.age)
            key = f"stay/malaria/{case.facility}/{case.week}/{case.number}"
            yield stay(key, random, place, MALARIA, case.day, case.sex, case.age)


@cache
def events():
    return [e for e in (*by_rate(), *births(), *malaria()) if e]
