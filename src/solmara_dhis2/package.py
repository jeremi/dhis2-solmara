"""Put the hierarchy, the reused definitions and Solmara's own additions together.

Usage: python -m solmara_dhis2.package build/metadata.json
"""

import calendar
import json
import re
import sys
from datetime import date
from pathlib import Path

from solmara_dhis2 import (
    additions,
    admissions,
    assumptions,
    clinic,
    hierarchy,
    reuse,
    world,
)
from solmara_dhis2.uid import uid

REUSED = Path(__file__).resolve().parents[2] / "metadata/reused.json"
PUBLIC_READ = {"public": "rw------", "users": {}, "userGroups": {}}
CHILD_PROGRAMME, POSTNATAL = "IpHINAT79UW", "ZzYYXq4fJie"
BCG_DOSE = "bx6fsa0t90x"
BIRTH_REGISTRATION = uid("attribute", "birth-registration-number")
AVERAGE_WEIGHT = "GxdhnY5wmHq"
DIARRHOEA_RATE = "JIVMtpjVZqJ"
# Coverage of nets, of preventive malaria treatment, and children under a net.
NETS, PREVENTIVE = {"Tt5TAvdfdVK"}, {"c8fABiNpT0B", "dwEq7wi6nXV"}
SLEPT = "nkjlWUMIdHh"
SAMPLE_FEEDBACK = "DzbxYtgmTO0"
WEIGHT_GAINED = uid("programindicator", "weight-gained-since-birth")


# Combined vaccine, measles vaccine, weight and the comment.
SHOWN_AT_VISITS = {"vTUhAUZFoys", "FqlgKAG8HOu", "GQY2lXrypjO", "OuJ6sgPyAbC"}


def reused():
    return json.loads(REUSED.read_text(encoding="utf-8"))


def add_birth_registration(metadata):
    """The number the civil registry issues. A health worker copies it in."""
    metadata["trackedEntityAttributes"].append(
        {
            "id": BIRTH_REGISTRATION,
            "name": "Birth registration number",
            "shortName": "Birth registration number",
            "code": "SOL_BIRTH_REGISTRATION",
            "description": "Issued by the civil registry. Empty until the birth is "
            "registered.",
            "valueType": "TEXT",
            "aggregationType": "NONE",
            "unique": False,
            "sharing": PUBLIC_READ,
        }
    )
    programme = next(p for p in metadata["programs"] if p["id"] == CHILD_PROGRAMME)
    rows = programme["programTrackedEntityAttributes"]
    rows.append(
        {
            "id": uid("programattribute", "birth-registration-number"),
            "program": {"id": CHILD_PROGRAMME},
            "trackedEntityAttribute": {"id": BIRTH_REGISTRATION},
            "displayInList": True,
            "searchable": True,
            "mandatory": False,
            "sortOrder": len(rows) + 1,
        }
    )


def add_waiting_list(metadata):
    """A ready-made list of the children whose planned visit is in the past."""
    metadata["programStageWorkingLists"] = [
        {
            "id": uid("workinglist", "waiting"),
            "name": "Waiting for a vaccine",
            "description": "The planned visit has passed and the child has not come.",
            "program": {"id": CHILD_PROGRAMME},
            "programStage": {"id": POSTNATAL},
            "programStageQueryCriteria": {
                "eventStatus": "OVERDUE",
                "enrollmentStatus": "ACTIVE",
                "order": "scheduledAt:asc",
                "displayColumnOrder": [
                    "w75KJ2mc4zz",
                    "zDhUuAYrxNC",
                    "scheduledAt",
                    "orgUnit",
                ],
            },
            "sharing": PUBLIC_READ,
        }
    ]


def add_late_bcg(metadata):
    """Children born at home get BCG at a later visit, so that stage needs it too."""
    stage = next(s for s in metadata["programStages"] if s["id"] == POSTNATAL)
    rows = stage["programStageDataElements"]
    for row in rows:
        row["displayInReports"] = row["dataElement"]["id"] in SHOWN_AT_VISITS
    rows.append(
        {
            "id": uid("stageelement", "postnatal-bcg"),
            "programStage": {"id": POSTNATAL},
            "dataElement": {"id": BCG_DOSE},
            "compulsory": False,
            "displayInReports": True,
            "sortOrder": len(rows) + 1,
        }
    )


def show_weight_gained(metadata):
    """Show the weight gained on a child's page instead of the average weight.

    On that page DHIS2 adds the birth weight to the latest weight and divides by the
    number of times the child was weighed. With several visits the result is wrong.
    """
    birth, latest = "#{A03MvHHogjR.UXz7xuGCEhU}", "#{ZzYYXq4fJie.GQY2lXrypjO}"
    indicators = metadata["programIndicators"]
    average = next(i for i in indicators if i["id"] == AVERAGE_WEIGHT)
    average["displayInForm"] = False
    name = "Weight gained since birth (g)"
    indicators.append(
        {
            "id": WEIGHT_GAINED,
            "name": name,
            "shortName": name,
            "description": "The latest weight minus the birth weight.",
            "program": {"id": CHILD_PROGRAMME},
            "expression": f"{latest} - {birth}",
            "filter": f"d2:hasValue({latest}) && d2:hasValue({birth})",
            "aggregationType": "AVERAGE",
            "analyticsType": "ENROLLMENT",
            "analyticsPeriodBoundaries": [
                {
                    "boundaryTarget": "ENROLLMENT_DATE",
                    "analyticsPeriodBoundaryType": kind,
                }
                for kind in (
                    "AFTER_START_OF_REPORTING_PERIOD",
                    "BEFORE_END_OF_REPORTING_PERIOD",
                )
            ],
            "decimals": 0,
            "displayInForm": True,
            "sharing": PUBLIC_READ,
        }
    )


def name_programme_districts(metadata):
    """Nets and preventive treatment reach some districts, so the charts say so.

    A chart without a split by place shows one figure. It counts only the districts of
    the programme, because the other women were never meant to be reached.
    """
    districts = {
        programme: [
            {"id": u["id"]}
            for u in metadata["organisationUnits"]
            if u.get("code") in assumptions.covered(programme)
        ]
        for programme in ("nets", "preventiveTreatment")
    }
    for saved in metadata["visualizations"] + metadata["maps"]:
        used = {
            item.get("indicator", {}).get("id")
            for view in saved.get("mapViews", [saved])
            for item in view.get("dataDimensionItems", [])
        }
        if not used & (NETS | PREVENTIVE) or used - NETS - PREVENTIVE - {SLEPT}:
            continue
        saved["name"] += " (programme districts)"
        if "mapViews" in saved:
            continue
        if "ou" in saved["columnDimensions"] + saved["rowDimensions"]:
            continue
        programme = "preventiveTreatment" if used & PREVENTIVE else "nets"
        saved.update(
            organisationUnits=districts[programme],
            organisationUnitLevels=[],
            userOrganisationUnit=False,
            userOrganisationUnitChildren=False,
        )
        if "ou" not in saved["filterDimensions"]:
            saved["filterDimensions"].append("ou")


def repair_age_indicators(metadata):
    """Four reused indicators do not measure what their names say."""
    found = {i["id"]: i for i in metadata["programIndicators"]}
    boys_at_ten, height = found["Kswd1r4qWLh"], found["ToQVD4irW3Q"]
    boys_at_ten["filter"] = boys_at_ten["filter"].replace("== 5", "== 10")
    height["expression"] = f"#{{{admissions.STAGE}.{admissions.HEIGHT}}}"
    for key in ("ToQVD4irW3Q", "Y7hKDSuqEtH", "hlPt8H4bUOQ"):
        found[key]["filter"] = found[key]["filter"].replace("<= 5", "< 5")


def count_diarrhoea_in_children(metadata):
    """The reused formula left out most cases and counted adults."""
    indicator = next(i for i in metadata["indicators"] if i["id"] == DIARRHOEA_RATE)
    indicator["numerator"] = "+".join(
        f"#{{{element}.{clinic.AGES[band]}}}"
        for element in ("U3jd8zVFKxY", "UfZcabJUVcZ", "nymNRxmnj4z")
        for band in ("from0to11m", "from12to59m")
    )
    indicator["numeratorDescription"] = "New cases of diarrhoea under five years"


def remove_sample_feedback(metadata):
    """One reused rule only prints formatting samples on every mother's page."""
    metadata["programRules"] = [
        r for r in metadata["programRules"] if r["id"] != SAMPLE_FEEDBACK
    ]
    metadata["programRuleActions"] = [
        a
        for a in metadata["programRuleActions"]
        if a["programRule"]["id"] != SAMPLE_FEEDBACK
    ]


def follow_the_atlas_year(metadata):
    """The fiscal year of Solmara starts on 1 July."""
    form = next(s for s in metadata["dataSets"] if s["periodType"] == "FinancialApril")
    form["periodType"] = "FinancialJuly"


def count_facilities_by_place(metadata):
    """Divide by the facilities of the place shown.

    The original counts the public group. That fails for a commune without a
    facility, and gives the national count for a zone.
    """
    count = f"#{{{additions.FACILITIES}}}"
    basics = {
        f"#{{{e}}}" for e in (additions.POWER, additions.WATER, additions.INTERNET)
    }
    for item in metadata["indicators"]:
        if item["numerator"] in basics:
            item["numerator"] += f" + 0 * {count}"
            item["denominator"] = count
            item["denominatorDescription"] = "Facilities"
            item["decimals"] = 0


def name_the_family_link(metadata):
    """People see this name on the page of a mother."""
    link = next(
        r
        for r in metadata["relationshipTypes"]
        if r["id"] == additions.MOTHER_AND_CHILD
    )
    link["name"] = link["fromToName"] = "Mother and child"


MONTHS = ["202512", *(f"2026{n:02}" for n in range(1, 12))]
# What each period meant in December 2026, when the figures ended.
FIXED_PERIODS = {
    "TODAY": ["20261130"],
    "YESTERDAY": ["20261130"],
    "LAST_3_DAYS": [f"202611{n}" for n in range(28, 31)],
    "LAST_7_DAYS": [f"202611{n}" for n in range(24, 31)],
    "LAST_14_DAYS": [f"202611{n}" for n in range(17, 31)],
    "THIS_MONTH": ["202611"],
    "LAST_MONTH": ["202611"],
    "LAST_3_MONTHS": MONTHS[-3:],
    "LAST_6_MONTHS": MONTHS[-6:],
    "LAST_12_MONTHS": MONTHS,
    "MONTHS_THIS_YEAR": MONTHS[1:],
    "THIS_QUARTER": ["2026Q4"],
    "LAST_QUARTER": ["2026Q3"],
    "LAST_4_QUARTERS": ["2025Q4", "2026Q1", "2026Q2", "2026Q3"],
    "QUARTERS_THIS_YEAR": ["2026Q1", "2026Q2", "2026Q3", "2026Q4"],
    "LAST_SIX_MONTH": ["2026S1"],
    "LAST_2_SIXMONTHS": ["2025S2", "2026S1"],
    "THIS_YEAR": ["2026"],
    "LAST_YEAR": ["2025"],
    "LAST_5_YEARS": ["2024", "2025", "2026"],
    "LAST_10_YEARS": ["2024", "2025", "2026"],
    "THIS_FINANCIAL_YEAR": ["2026July"],
    "LAST_FINANCIAL_YEAR": ["2025July"],
}
MOVING_NAME = re.compile(
    r"\b(this and last|this year vs last|this|last)[ -]"
    r"(two years|(financial )?years?( April)?|six-?months?|quarter|month"
    r"|\d+ (days|months|quarters|years|m|q))\b",
    re.IGNORECASE,
)


# How DHIS2 writes a fiscal year, and the month in which it starts.
FISCAL_YEARS = {"April": 4, "July": 7, "Oct": 10, "Nov": 11}


def span(period):
    """The first and last day or month of a DHIS2 period, as (year, month, day)."""
    year, rest = int(period[:4]), period[4:]
    if rest in FISCAL_YEARS:
        month = FISCAL_YEARS[rest]
        return (year, month, 0), (year + 1, month - 1, 0)
    if rest[:1] in ("Q", "S"):
        size = {"Q": 3, "S": 6}[rest[0]]
        end = int(rest[1:]) * size
        return (year, end - size + 1, 0), (year, end, 0)
    if rest[:1] == "W":
        monday, sunday = (date.fromisocalendar(year, int(rest[1:]), d) for d in (1, 7))
        return (
            (monday.year, monday.month, monday.day),
            (sunday.year, sunday.month, sunday.day),
        )
    one = (year, int(rest[:2] or 0), int(rest[2:4] or 0))
    return one, one


def in_words(periods):
    """Say which time these periods cover."""

    def say(point):
        year, month, day = point
        name = calendar.month_name[month] if month else ""
        return " ".join(str(part) for part in (day or "", name, year) if part)

    spans = sorted(span(p) for p in periods)
    first, last = say(spans[0][0]), say(spans[-1][1])
    if first == last:
        return first
    joined = "and" if len(periods) == 2 and all(len(p) == 4 for p in periods) else "to"
    return f"{first} {joined} {last}"


def fix_periods(metadata):
    """The figures end in November 2026, so no chart may follow today's date."""
    for kind in ("visualizations", "maps", "eventVisualizations"):
        for saved in metadata[kind]:
            for view in saved.get("mapViews", [saved]):
                moving = [p for p in view.get("rawPeriods") or [] if p in FIXED_PERIODS]
                fixed = [
                    p["id"]
                    for p in view.get("periods") or []
                    if p["id"] not in FIXED_PERIODS
                ]
                for name in moving:
                    fixed += FIXED_PERIODS[name]
                if moving:
                    view["periods"] = [{"id": p} for p in sorted(set(fixed))]
                    view["rawPeriods"] = []
                view["relativePeriods"] = {}
                shown = [p["id"] for p in view.get("periods") or []]
                if not shown and view.get("startDate") and view.get("endDate"):
                    days = view["startDate"], view["endDate"]
                    shown = [day[:10].replace("-", "") for day in days]
                if shown and MOVING_NAME.search(saved["name"]):
                    saved["name"] = MOVING_NAME.sub(in_words(shown), saved["name"])


def build():
    metadata = {**hierarchy.build(), **reused()}
    add_birth_registration(metadata)
    add_late_bcg(metadata)
    add_waiting_list(metadata)
    show_weight_gained(metadata)
    name_programme_districts(metadata)
    count_diarrhoea_in_children(metadata)
    repair_age_indicators(metadata)
    remove_sample_feedback(metadata)
    follow_the_atlas_year(metadata)
    fix_periods(metadata)
    count_facilities_by_place(metadata)
    name_the_family_link(metadata)
    types = {t["factor"]: t["id"] for t in metadata["indicatorTypes"]}
    for kind, items in additions.metadata(types).items():
        metadata[kind] = metadata[kind] + items
    facilities = [
        {"id": u["id"]}
        for u in metadata["organisationUnits"]
        if u["id"] in hierarchy.facility_ids()
    ]
    for item in metadata["dataSets"] + metadata["programs"]:
        if item["id"] in reuse.NATIONAL | {additions.PLANNING, additions.ASSESSMENT}:
            item["organisationUnits"] = facilities
        if item["id"] == additions.ASSESSMENT:
            item["openFuturePeriods"] = 1  # The figures include the year still running.
    # Hospitals do not send the monthly illness form. Only places with beds admit.
    known = world.facilities()
    for key, places in (
        (clinic.MORBIDITY, {k for k, f in known.items() if not f.is_hospital}),
        (admissions.PROGRAMME, admissions.wards()),
    ):
        item = next(
            i for i in metadata["dataSets"] + metadata["programs"] if i["id"] == key
        )
        item["organisationUnits"] = [
            {"id": hierarchy.facility_id(k)} for k in sorted(places)
        ]
    return metadata


if __name__ == "__main__":
    result = build()
    Path(sys.argv[1]).write_text(
        json.dumps(result, ensure_ascii=False), encoding="utf-8"
    )
    print({kind: len(items) for kind, items in result.items()})
