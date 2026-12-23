"""Individual records for Marindi and Pyr, taken from the same simulated people.

Usage: python -m solmara_dhis2.records build
"""

import json
import sys
from datetime import date, timedelta
from functools import cache
from itertools import pairwise
from pathlib import Path

from solmara_dhis2 import (
    additions,
    admissions,
    atlas,
    figures,
    package,
    simulate,
    world,
)
from solmara_dhis2.hierarchy import facility_id
from solmara_dhis2.uid import uid
from solmara_dhis2.world import DETAIL_DISTRICT, END, PYR_COMMUNE, START, rng

PERSON = "nEenWmSyUEp"
MOTHERS, CHILDREN, CASES = "WSGAb5XwJ3Y", "IpHINAT79UW", "VBqh0ynB2wv"
FIRST_VISIT, NEXT_VISIT = "WZbXY0S00lP", "edqlbukwRfQ"
CARE_AT_BIRTH = "PFDfvmGpsR3"
EARLIER_BIRTH, EARLIER_OUTCOME = "PUZaKR0Jh2k", "mrVkW9h2Rdp"
BIRTH, POSTNATAL = "A03MvHHogjR", "ZzYYXq4fJie"
CASE_STAGE = "pTo4uMt3xur"
FIRST, LAST, NUMBER = "w75KJ2mc4zz", "zDhUuAYrxNC", "lZGmxYbs97q"
GENDER, BORN = "cejWyOfXge6", "gHGyrwKPzej"
PENTA_DOSE, MEASLES_DOSE = "vTUhAUZFoys", "FqlgKAG8HOu"
BCG_DOSE, POLIO_DOSE = "bx6fsa0t90x", "ebaJjqltK5N"
BIRTH_WEIGHT, WEIGHT, APGAR = "UXz7xuGCEhU", "GQY2lXrypjO", "a3kGcGDCuk6"
COMMENT = "OuJ6sgPyAbC"
CARD_NOTE = "Copied from the vaccination card from abroad"
DAY = timedelta(days=1)


def in_detail(clinic):
    f = world.facilities()[clinic]
    return f.district == DETAIL_DISTRICT or f.commune == PYR_COMMUNE


def pairs(name, key, values):
    return [{name: k, key: str(v)} for k, v in values.items() if v not in (None, "")]


def event(program, stage, key, day, facility, values):
    return {
        "event": uid("event", key),
        "program": program,
        "programStage": stage,
        "orgUnit": facility_id(facility),
        "occurredAt": day.isoformat(),
        "status": "COMPLETED",
        "completedAt": day.isoformat(),
        "dataValues": pairs("dataElement", "value", values),
    }


def entity(key, program, facility, day, status, attributes, events):
    return {
        "trackedEntity": uid("person", key),
        "trackedEntityType": PERSON,
        "orgUnit": facility_id(facility),
        "enrollments": [
            {
                "enrollment": uid("enrollment", key),
                "program": program,
                "orgUnit": facility_id(facility),
                "enrolledAt": day.isoformat(),
                "occurredAt": day.isoformat(),
                "status": status,
                "attributes": pairs("attribute", "value", attributes),
                "events": events,
            }
        ],
    }


def by_id():
    return {facility_id(k): f for k, f in world.facilities().items()}


@cache
def homes(commune):
    """Outlines of the built-up areas in a commune."""
    places = {
        p["place_id"]
        for p in atlas.table("data/administrative/solmara-gazetteer.csv")
        if p["commune_code"] == commune
    }
    return [
        f["geometry"]["coordinates"][0]
        for f in atlas.geojson("data/country/built-up.geojson")
        if f["properties"]["settlementId"] in places
        and f["geometry"]["type"] == "Polygon"
    ]


def inside(x, y, ring):
    odd = False
    for (x1, y1, *_), (x2, y2, *_) in pairwise(ring):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            odd = not odd
    return odd


def household(random, facility):
    """A point in a built-up area, more often one close to the facility."""
    rings = homes(facility.commune)
    weights = [
        1 / (0.01 + world.distance(ring[0][:2], facility.point)) ** 2 for ring in rings
    ]
    ring = random.choices(rings, weights)[0]
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    while True:
        x = round(random.uniform(min(xs), max(xs)), 5)
        y = round(random.uniform(min(ys), max(ys)), 5)
        if inside(x, y, ring):
            return [x, y]


def record_number(key):
    """A stable health record number, unrelated to any national number."""
    return "HR-" + uid("record", key)[1:].upper()


def mother(woman):
    events = []
    if woman.earlier_birth:
        key, day = f"{woman.key}/earlier", woman.earlier_birth
        values = {EARLIER_OUTCOME: "Live born"}
        events.append(event(MOTHERS, EARLIER_BIRTH, key, day, woman.clinic, values))
    for visit in woman.visits:
        values = {
            "roKuXYfw1BW": (visit.day - woman.last_period).days // 7,
            "M4HEOoEFTAT": visit.systolic,
            "dyYdfamSY2Z": visit.diastolic,
            "vANAXwtLwcT": visit.haemoglobin,
        }
        if visit.number == 1:
            values |= {"w4ky6EkVahL": woman.last_period, "Kb6kZzUCJi1": "true"}
        stage = FIRST_VISIT if visit.number == 1 else NEXT_VISIT
        key = f"{woman.key}/anc/{visit.number}"
        events.append(event(MOTHERS, stage, key, visit.day, woman.clinic, values))
    if woman.birthplace and START <= woman.delivered <= END:
        method = "Caesarian section" if woman.caesarean else "Spontaneous vaginal"
        values = {
            "V5PR8Kw8ZnC": "1",
            "spkG704sTh6": method,
            "n1rtSHYf6O6": facility_id(woman.birthplace),
        }
        key = f"{woman.key}/birth"
        events.append(
            event(
                MOTHERS, CARE_AT_BIRTH, key, woman.delivered, woman.birthplace, values
            )
        )
    if not events:
        return None
    attributes = {
        NUMBER: record_number(woman.key),
        FIRST: woman.given,
        LAST: woman.family,
        BORN: woman.born,
    }
    day = woman.visits[0].day if woman.visits else woman.delivered
    status = "COMPLETED" if woman.delivered <= END else "ACTIVE"
    return entity(woman.key, MOTHERS, woman.clinic, day, status, attributes, events)


def child_weight(child, day):
    """Grams from an ordinary growth curve, with a little variation."""
    months = (day - child.born).days / 30.4
    gain = 900 * min(months, 4) + 420 * max(0, min(months, 12) - 4)
    gain += 190 * max(0, months - 12)
    factor = rng(child.key, "growth").gauss(1, 0.07)
    return round(((child.grams or 3150) + gain * factor) / 10) * 10


def child_record(child):
    events = []
    at_birth = next(
        (
            d
            for d in child.doses
            if d.vaccine == "bcg" and d.facility == child.birthplace
        ),
        None,
    )
    if child.birthplace and child.born >= START:
        values = {BIRTH_WEIGHT: child.grams, APGAR: child.apgar}
        if at_birth:
            values |= {BCG_DOSE: "true", POLIO_DOSE: "0"}
        key = f"{child.key}/birth"
        events.append(event(CHILDREN, BIRTH, key, child.born, child.birthplace, values))
    if child.abroad:
        events += foreign_card(child)
    for dose in child.doses:
        if dose is at_birth and child.birthplace and child.born >= START:
            continue
        values = {WEIGHT: child_weight(child, dose.day)}
        if dose.vaccine == "bcg":
            values[BCG_DOSE] = "true"
        elif dose.vaccine.startswith("penta"):
            values[PENTA_DOSE] = dose.vaccine[-1]
        else:
            values[MEASLES_DOSE] = "true"
        if dose.outreach:
            values[COMMENT] = "Given during an outreach visit"
        key = f"{child.key}/{dose.vaccine}"
        events.append(event(CHILDREN, POSTNATAL, key, dose.day, dose.facility, values))
    for vaccine, day in child.due:
        # DHIS2 shows a planned visit in the past as overdue.
        planned = event(
            CHILDREN, POSTNATAL, f"{child.key}/due/{vaccine}", day, child.clinic, {}
        )
        del planned["occurredAt"], planned["completedAt"]
        events.append(planned | {"status": "SCHEDULE", "scheduledAt": day.isoformat()})
    if not events:
        return None
    attributes = {
        NUMBER: record_number(child.key),
        FIRST: child.given,
        LAST: child.family,
        GENDER: "Female" if child.sex == "F" else "Male",
        package.BIRTH_REGISTRATION: child.registration,
    }
    events.sort(key=lambda e: e.get("occurredAt") or e["scheduledAt"])
    day = date.fromisoformat(events[0].get("occurredAt") or events[0]["scheduledAt"])
    if child.abroad:
        day = child.doses[0].day  # Enrolled here on the first visit.
    # The date of birth is the second date, so that ages and due dates are right.
    clinic = child.birthplace if child.born >= START else ""
    record = entity(
        child.key, CHILDREN, clinic or child.clinic, day, "ACTIVE", attributes, events
    )
    record["enrollments"][0]["occurredAt"] = child.born.isoformat()
    return record


def foreign_card(child):
    for vaccine, day in (
        ("bcg", date(2023, 8, 18)),
        ("penta-1", date(2023, 10, 4)),
        ("penta-2", date(2023, 11, 8)),
        ("penta-3", date(2023, 12, 13)),
    ):
        values = {COMMENT: CARD_NOTE}
        if vaccine == "bcg":
            values[BCG_DOSE] = "true"
        else:
            values[PENTA_DOSE] = vaccine[-1]
        key = f"{child.key}/card/{vaccine}"
        yield event(CHILDREN, POSTNATAL, key, day, child.clinic, values)


@cache
def entities():
    # The district hospital in Marindi also delivers babies for Ketterin.
    detail = [
        w
        for w in simulate.women()
        if in_detail(w.clinic) or (w.birthplace and in_detail(w.birthplace))
    ]
    kept = {w.child.key for w in detail} | {simulate.casimo().key}
    result = [mother(w) for w in detail]
    result += [child_record(c) for c in simulate.children() if c.key in kept]
    return [r for r in result if r]


def relationships():
    """A link from each mother to her child, when both have a record."""
    known = {e["trackedEntity"] for e in entities()}
    links = []
    for woman in simulate.women():
        pair = uid("person", woman.key), uid("person", woman.child.key)
        if known.issuperset(pair):
            links.append(
                {
                    "relationship": uid("relationship", woman.key),
                    "relationshipType": additions.MOTHER_AND_CHILD,
                    "from": {"trackedEntity": {"trackedEntity": pair[0]}},
                    "to": {"trackedEntity": {"trackedEntity": pair[1]}},
                }
            )
    return links


@cache
def malaria_cases():
    """One anonymous event for each case in the weekly reports since January 2025."""
    events = []
    for case in figures.malaria_people():
        if not case.week.startswith(("2025", "2026")):
            continue
        item = event(
            CASES,
            CASE_STAGE,
            f"case/{case.facility}/{case.week}/{case.number}",
            case.day,
            case.facility,
            {"qrur9Dvnyt5": case.age, "oZg33kd9taw": case.sex},
        )
        item["geometry"] = {
            "type": "Point",
            "coordinates": household(case.random, world.facilities()[case.facility]),
        }
        events.append(item)
    return events


def birth_notification():
    """What the hospital sends to the civil registry about Nela. Nothing else."""
    elvessa = next(w for w in simulate.women() if w.key == "ELVESSA")
    nela = elvessa.child
    reference = uid("event", f"{nela.key}/birth")
    return {
        "transactionId": reference,
        "child": {
            "givenName": nela.given,
            "familyName": nela.family,
            "sex": "female",
            "birthDate": nela.born.isoformat(),
            "placeOfBirth": nela.birthplace,
            "weightAtBirthKg": nela.grams / 1000,
        },
        "mother": {
            "givenName": elvessa.given,
            "familyName": elvessa.family,
            "birthDate": elvessa.born.isoformat(),
            "homeCommune": "XS-020205",
        },
        "father": {"givenName": "Torv", "familyName": "Corgan"},
        "comment": f"DHIS2 event {reference}",
    }


def write(folder):
    everyone = entities()
    events = sum(len(n["events"]) for e in everyone for n in e["enrollments"])
    for name, content in (
        ("tracker.json", {"trackedEntities": everyone}),
        ("relationships.json", {"relationships": relationships()}),
        ("cases.json", {"events": malaria_cases()}),
        ("stays.json", {"events": admissions.events()}),
        ("birth-notification.json", birth_notification()),
    ):
        (folder / name).write_text(json.dumps(content), encoding="utf-8")
    print(len(everyone), "people", events, "events", len(malaria_cases()), "cases")
    print(len(admissions.events()), "hospital stays")


if __name__ == "__main__":
    write(Path(sys.argv[1]))
