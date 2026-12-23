"""Put the hierarchy, the reused definitions and Solmara's own additions together.

Usage: python -m solmara_dhis2.package build/metadata.json
"""

import json
import sys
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
    types = {t["factor"]: t["id"] for t in metadata["indicatorTypes"]}
    for kind, items in additions.metadata(types).items():
        metadata[kind] = metadata[kind] + items
    facilities = [
        {"id": u["id"]}
        for u in metadata["organisationUnits"]
        if u["id"] in hierarchy.facility_ids()
    ]
    for item in metadata["dataSets"] + metadata["programs"]:
        if item["id"] in reuse.NATIONAL | {additions.PLANNING}:
            item["organisationUnits"] = facilities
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
