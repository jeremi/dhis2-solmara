"""The places, rates and people the simulation draws on, all read from the atlas."""

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from functools import cache
from random import Random

from solmara_dhis2 import atlas

SEED = "solmara-health-data-1"
START, END = date(2024, 1, 1), date(2026, 11, 30)
YEARS = (2024, 2025, 2026)
DETAIL_DISTRICT = "XS-0202"
PYR_COMMUNE = "XS-030310"


@dataclass(frozen=True)
class Facility:
    id: str
    name: str
    level: str
    zone: str
    commune: str
    district: str
    point: tuple
    services: frozenset
    refers_to: str
    residents: int
    births_at: str = field(default="")
    vaccines_at: str = field(default="")

    @property
    def is_hospital(self):
        return "hospital" in self.level


def rng(*key):
    return Random("/".join((SEED, *map(str, key))))


def poisson(random, mean):
    limit, k, product = math.exp(-mean), 0, random.random()
    while product > limit:
        k += 1
        product *= random.random()
    return k


def distance(a, b):
    return math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1])


@cache
def facilities():
    places = {
        p["place_id"]: p
        for p in atlas.table("data/administrative/solmara-gazetteer.csv")
    }
    rows = {f["id"]: f for f in atlas.table("data/health/facilities.csv")}

    def point(f):
        return float(f["longitude"]), float(f["latitude"])

    def birthplace(key):
        """The delivery room of the commune, else the nearest hospital.

        A small delivery room serves its commune. A district without a hospital
        follows the referrals.
        """
        near = [
            r
            for r in rows.values()
            if r["communeCode"] == rows[key]["communeCode"]
            and "planned-delivery" in r["services"].split(",")
        ] or [
            r
            for r in rows.values()
            if r["districtCode"] == rows[key]["districtCode"]
            and "hospital" in r["level"]
        ]
        if near:
            here = point(rows[key])
            return min(near, key=lambda r: (distance(here, point(r)), r["id"]))["id"]
        while "hospital" not in rows[key]["level"]:
            key = rows[key]["refersTo"]
        return key

    def vaccines(key):
        f = rows[key]
        if "immunisation" in f["services"].split(","):
            return key
        near = [
            r
            for r in rows.values()
            if r["districtCode"] == f["districtCode"]
            and "immunisation" in r["services"].split(",")
        ]
        return min(near, key=lambda r: (distance(point(f), point(r)), r["id"]))["id"]

    return {
        key: Facility(
            id=key,
            name=f["name"],
            level=f["level"],
            zone=places[f["settlementId"]]["zone"],
            commune=f["communeCode"],
            district=f["districtCode"],
            point=point(f),
            services=frozenset(f["services"].split(",")),
            refers_to=f["refersTo"],
            residents=int(f["catchmentPopulation"]),
            births_at=birthplace(key),
            vaccines_at="" if "hospital" in f["level"] else vaccines(key),
        )
        for key, f in rows.items()
    }


@cache
def catchment_shares():
    """Residents of each commune by the facility they use first."""
    places = {
        p["place_id"]: p["commune_code"]
        for p in atlas.table("data/administrative/solmara-gazetteer.csv")
    }
    shares = defaultdict(lambda: defaultdict(int))
    for r in atlas.table("data/health/catchments.csv"):
        shares[places[r["placeId"]]][r["facilityId"]] += int(r["residents"])
    return {commune: dict(sorted(row.items())) for commune, row in shares.items()}


@cache
def population():
    rows = atlas.table("data/country/population-by-year.csv", "population-commit")
    return {(r["areaCode"], int(r["year"])): r for r in rows}


@cache
def age_groups():
    """Children under five and women aged 15 to 49 in each commune in 2026."""
    young, women = defaultdict(int), defaultdict(int)
    bands = {"15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49"}
    for r in atlas.table("data/country/population-by-age.csv", "population-commit"):
        if r["ageBand"] == "0-4":
            young[r["areaCode"]] += int(r["residents"])
        if r["sex"] == "female" and r["ageBand"] in bands:
            women[r["areaCode"]] += int(r["residents"])
    return young, women


def split(total, weights):
    """Split a whole number by weight without losing anyone."""
    exact = {k: total * w / sum(weights.values()) for k, w in weights.items()}
    parts = {k: int(v) for k, v in exact.items()}
    order = sorted(exact, key=lambda k: (parts[k] - exact[k], k))
    for k in order[: total - sum(parts.values())]:
        parts[k] += 1
    return parts


@cache
def births_by_facility(year):
    """Estimated births of the year among the people each facility serves."""
    totals = defaultdict(int)
    for commune, shares in catchment_shares().items():
        births = int(population()[commune, min(year, 2026)]["estimatedBirths"])
        for key, n in split(births, shares).items():
            totals[key] += n
    return dict(totals)


@cache
def coverage():
    return {
        (r["indicator"], r["zone"], int(r["year"])): int(r["percent"]) / 100
        for r in atlas.table("data/health/coverage.csv")
    }


@cache
def names():
    """Given and family names already used in public atlas files, recombined."""
    given, family, known = {"F": set(), "M": set()}, set(), set()
    people = [
        (p["givenName"], p["familyName"])
        for p in atlas.table("data/country/people.csv")
        + atlas.table("data/country/registration-staff.csv", "population-commit")
    ]
    people += [
        tuple(s["name"].split(" ", 1))
        for s in atlas.table("data/country/staff.csv")
        + atlas.table("data/health/staff.csv")
    ]
    for first, last in people:
        if (
            first == "Marindi"
        ):  # Also the name of a town, which would confuse a presenter.
            continue
        given["F" if first.endswith("a") or first in FEMALE else "M"].add(first)
        family.add(last)
        known.add((first, last))
    known.add(("Nela", "Corgan"))  # Born in March 2026, so not in the people file.
    return {k: sorted(v) for k, v in given.items()}, sorted(family), known


# Given names in the atlas that do not end in "a" but belong to women or girls.
FEMALE = {"Halvi", "Ruvi", "Ysel", "Myrth"}


def person(random, sex, family=None):
    given, families, known = names()
    while True:
        name = random.choice(given[sex]), family or random.choice(families)
        if name not in known:
            return name
