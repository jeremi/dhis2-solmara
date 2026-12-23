"""What first-line clinics report besides vaccines and visits.

Illness by age, malaria tests and treatment, bed nets, preventive malaria treatment,
breastfeeding and weight for height. Nets, treatment and breastfeeding belong to
visits and doses that the simulation already holds, so no share can pass 100%.
"""

from collections import Counter
from datetime import date
from functools import cache

from solmara_dhis2 import assumptions, atlas, figures, simulate, world
from solmara_dhis2.assumptions import percent
from solmara_dhis2.world import rng

MORBIDITY = "eZDhcZi6FLP"
AGES = {
    "from0to11m": "S34ULMcHMca",
    "from12to59m": "wHBMVthqIX4",
    "from5to14": "SdOUI2yT46H",
    "from15": "jOkIbJVhECg",
}
REFERRED_YOUNG, REFERRED_OLDER = "o2gxEt6Ek2C", "ba1FkzknqS8"
TEST_POSITIVE, TEST_NEGATIVE = "wZwzzRnr9N4", "Qk9nnX0i7lZ"
TREATED_IN_A_DAY, TREATED_LATER = "AFM5H0wNq3t", "d92E7cpMvdl"
NET_AT_FIRST_VISIT = "ybzlGLjWwnK"
PREVENTIVE = {1: "bqK6eSIwo3h", 2: "V37YqbqpEhV"}
SLEPT_UNDER_NET, BREASTFED = "GCGfEY82Wz6", "pEOVd4Z3TAS"
WELL, MODERATE, SEVERE = "qPVDd87kS9Z", "pnL2VG8Bn7N", "lVsbKXoF0zX"
TREATED_WITHIN_A_DAY = 0.70
# Weighings of a child between one and five at a clinic, each year.
GROWTH_CHECKS = 0.6
# The drug is not given in the first three months of pregnancy.
SAFE_FROM = 13 * 7
SAFE_AT_FIRST_VISIT = 0.61  # Share of first visits that come after that.
# Wasting rises in the rainy months, when food runs short.
WASTING_SEASON = {12: 1.2, 1: 1.2, 2: 1.2, 3: 1.2, 4: 1.0}
WASTING_OTHERWISE = 0.9


def age_band(years):
    if years >= 15:
        return AGES["from15"]
    if years >= 5:
        return AGES["from5to14"]
    return AGES["from0to11m" if years == 0 else "from12to59m"]


@cache
def rates():
    return {
        (r["conditionId"], r["zone"]): float(r["casesPer1000"])
        for r in atlas.table("data/health/condition-rates.csv")
    }


@cache
def season(condition, month):
    if not condition:
        return 1.0
    return next(
        float(r["factor"])
        for r in atlas.table("data/health/seasonality.csv")
        if r["conditionId"] == condition and int(r["month"]) == month
    )


def yearly_rate(row, zone):
    """New cases each year per 1,000 residents."""
    if row["condition"]:
        return rates()[row["condition"], zone] * float(row["share"]) / 100
    return float(row["per1000"])


def first_line():
    return [f for f in world.facilities().values() if not f.is_hospital]


def illness():
    """(element, combo, month, facility, number) for new cases, returns, referrals."""
    for facility in first_line():
        busy = max(0.7, rng("busy", facility.id).gauss(1, 0.1))
        for row in assumptions.table("clinic-visits"):
            yearly = yearly_rate(row, facility.zone) * facility.residents / 1000
            for month in figures.MONTHS:
                random = rng("illness", facility.id, row["new"], month)
                mean = yearly * busy / 12 * season(row["condition"], int(month[4:]))
                referred = Counter()
                for band, combo in AGES.items():
                    share = float(row[band]) / 100
                    new = world.poisson(random, mean * share)
                    yield row["new"], combo, month, facility.id, new
                    if row["followUp"]:
                        back = new * float(row["followUpPercent"]) / 100
                        again = world.poisson(random, back)
                        yield row["followUp"], combo, month, facility.id, again
                    if row["referral"]:
                        chance = float(row["referredPercent"]) / 100
                        young = band in {"from0to11m", "from12to59m"}
                        group = REFERRED_YOUNG if young else REFERRED_OLDER
                        referred[group] += sum(
                            random.random() < chance for _ in range(new)
                        )
                for combo, n in referred.items():
                    yield row["referral"], combo, month, facility.id, n


def malaria():
    """The cases of the weekly report, by month and age, and the negative tests."""
    for case in figures.malaria_people():
        month = case.day.strftime("%Y%m")
        random = rng("treated", case.facility, case.week, case.number)
        combo = age_band(case.age)
        treated = (
            TREATED_IN_A_DAY
            if random.random() < TREATED_WITHIN_A_DAY
            else TREATED_LATER
        )
        yield TEST_POSITIVE, combo, month, case.facility, 1
        yield treated, combo, month, case.facility, 1
    for facility in first_line():
        yearly = float(assumptions.by_zone()[facility.zone]["negativeTestsPer1000"])
        mean = facility.residents * yearly / 1000 / 12
        for month in figures.MONTHS:
            random = rng("negative", facility.id, month)
            for band, share in zip(AGES, (0.10, 0.25, 0.20, 0.45), strict=True):
                n = world.poisson(random, mean * share)
                yield TEST_NEGATIVE, AGES[band], month, facility.id, n


def preventive_doses(woman, zone):
    """Visits at which a woman gets preventive treatment. The second needs a first."""
    first = percent(zone, "preventiveDose1")
    second = percent(zone, "preventiveDose2")
    random = rng("preventive", woman.key)
    accepts, returns = random.random(), random.random()
    if accepts >= first / SAFE_AT_FIRST_VISIT:
        return set()
    early = {
        v.number for v in woman.visits if (v.day - woman.last_period).days < SAFE_FROM
    }
    if 1 in early:
        return set()
    return {1, 2} if returns < second / first else {1}


def prevention():
    """(element, combo, day, facility) for nets, preventive doses and feeding."""
    nets = assumptions.covered("nets")
    treated = assumptions.covered("preventiveTreatment")
    for woman in simulate.women():
        clinic = world.facilities()[woman.clinic]
        doses = set()
        if clinic.district in treated:
            doses = preventive_doses(woman, clinic.zone)
        for visit in woman.visits:
            if visit.number in doses:
                element = PREVENTIVE[visit.number]
                yield element, figures.FIXED, visit.day, woman.clinic
            net = rng("net", woman.key).random() < percent(
                clinic.zone, "netAtFirstVisit"
            )
            if visit.number == 1 and net and clinic.district in nets:
                yield NET_AT_FIRST_VISIT, figures.FIXED, visit.day, woman.clinic
    for child in [w.child for w in simulate.women()] + [simulate.casimo()]:
        for dose in child.doses:
            zone = world.facilities()[dose.facility].zone
            random = rng("asked", child.key, dose.vaccine)
            older = (dose.day - child.born).days >= 365
            combo = figures.AGE_AND_PLACE[dose.outreach, older]
            if dose.vaccine.startswith("measles"):
                if random.random() < percent(zone, "sleptUnderNet"):
                    yield SLEPT_UNDER_NET, combo, dose.day, dose.facility
            elif (
                dose.vaccine == "penta-3"
                and not older
                and random.random() < percent(zone, "breastfedAtPenta3")
            ):
                yield BREASTFED, combo, dose.day, dose.facility


def weight_class(random, zone, month):
    factor = WASTING_SEASON.get(month, WASTING_OTHERWISE)
    luck = random.random()
    severe = percent(zone, "severeWasting") * factor
    if luck < severe:
        return SEVERE
    moderate = percent(zone, "moderateWasting") * factor
    return MODERATE if luck < severe + moderate else WELL


def weighings():
    """Every vaccination visit after birth, and growth checks from one year on."""
    for child in [w.child for w in simulate.women()] + [simulate.casimo()]:
        for dose in child.doses:
            if (dose.day - child.born).days < 7:
                continue
            zone = world.facilities()[dose.facility].zone
            older = (dose.day - child.born).days >= 365
            random = rng("weighed", child.key, dose.vaccine)
            result = weight_class(random, zone, dose.day.month)
            combo = figures.AGE_AND_PLACE[dose.outreach, older]
            yield result, combo, dose.day, dose.facility
    for facility in first_line():
        for month in figures.MONTHS:
            random = rng("growth", facility.id, month)
            births = world.births_by_facility(int(month[:4])).get(facility.id, 0)
            for _ in range(world.poisson(random, births * 4 * GROWTH_CHECKS / 12)):
                combo = figures.AGE_AND_PLACE[False, True]
                day = date(int(month[:4]), int(month[4:]), 15)
                yield (
                    weight_class(random, facility.zone, day.month),
                    combo,
                    day,
                    facility.id,
                )


@cache
def values():
    """Every number above, for the months whose report arrived."""
    counts = Counter()
    for element, combo, month, facility, n in (*illness(), *malaria()):
        counts[MORBIDITY, element, combo, month, facility] += n
    for element, combo, day, facility in prevention():
        mothers = element == NET_AT_FIRST_VISIT or element in PREVENTIVE.values()
        form = figures.REPRODUCTIVE if mothers else figures.CHILD_HEALTH
        counts[form, element, combo, day.strftime("%Y%m"), facility] += 1
    for element, combo, day, facility in weighings():
        month = day.strftime("%Y%m")
        counts[figures.CHILD_HEALTH, element, combo, month, facility] += 1
    return [
        figures.Value(*key, n)
        for key, n in sorted(counts.items())
        if n and (key[4], key[3]) in figures.reports()
    ]
