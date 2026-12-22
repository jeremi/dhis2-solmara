"""Put the hierarchy, the reused definitions and Solmara's own additions together.

Usage: python -m solmara_dhis2.package build/metadata.json
"""

import json
import sys
from pathlib import Path

from solmara_dhis2 import additions, hierarchy, reuse
from solmara_dhis2.uid import uid

REUSED = Path(__file__).resolve().parents[2] / "metadata/reused.json"
PUBLIC_READ = {"public": "rw------", "users": {}, "userGroups": {}}
CHILD_PROGRAMME, POSTNATAL = "IpHINAT79UW", "ZzYYXq4fJie"
BCG_DOSE = "bx6fsa0t90x"
BIRTH_REGISTRATION = uid("attribute", "birth-registration-number")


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


def build():
    metadata = {**hierarchy.build(), **reused()}
    add_birth_registration(metadata)
    add_late_bcg(metadata)
    add_waiting_list(metadata)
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
    return metadata


if __name__ == "__main__":
    result = build()
    Path(sys.argv[1]).write_text(
        json.dumps(result, ensure_ascii=False), encoding="utf-8"
    )
    print({kind: len(items) for kind, items in result.items()})
