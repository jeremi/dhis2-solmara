"""Clean DHIS2 metadata exported from the Sierra Leone demo so it can be reused.

Only definitions are kept, with their ids. People, sharing rules, places, custom
HTML forms and notifications are removed. No data value or record is read.

Usage: python -m solmara_dhis2.reuse <folder with exports> metadata/reused.json
"""

import json
import re
import sys
from pathlib import Path

KEPT = (
    "categoryOptions",
    "categories",
    "categoryCombos",
    "categoryOptionCombos",
    "legendSets",
    "options",
    "optionSets",
    "dataElements",
    "indicatorTypes",
    "indicators",
    "dataSets",
    "trackedEntityAttributes",
    "trackedEntityTypes",
    "programs",
    "programStages",
    "programStageSections",
    "programIndicators",
    "programRuleVariables",
    "programRules",
    "programRuleActions",
)
PRIVATE = {
    "created",
    "lastUpdated",
    "createdBy",
    "lastUpdatedBy",
    "user",
    "sharing",
    "access",
    "favorite",
    "favorites",
    "attributeValues",
    "organisationUnits",
    "href",
    "notificationTemplates",
    "notificationRecipients",
    "dataEntryForm",
    "relatedProgram",
    "compulsoryDataElementOperands",
    "workflow",
}
SHARED = {"dataElements", "optionSets", "categories", "categoryOptions"}
WITH_DATA = {"dataSets", "programs", "programStages", "trackedEntityTypes"}
# DHIS2 creates these four itself, with the same ids everywhere.
BUILT_IN = {"bjDvmb4bfuf", "HllvX50cXC0", "xYerKDKCefk", "GLevLNI9wkl"}


# Their numerators count births and BCG at the hospital, for families of several
# districts. Divided by local residents they pass 100% in one district and sink in
# the next.
BY_PLACE_OF_SERVICE = {
    "FnYCr2EAzWS", "iCBpPh3ehjg", "n5nS0SmkUpq", "Z33QjkcycFQ",
    "Q3M7Htpzg1Y", "elTqMUTRgdk", "n0GE1ISYrdM",
}  # fmt: skip


def clean(value):
    if isinstance(value, dict):
        return {
            k: clean(v)
            for k, v in value.items()
            if k not in PRIVATE
            and not k.startswith("display")
            or k in ("displayInList", "displayInReports", "displayInForm")
        }
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def adapt(objects):
    """Make the few changes Solmara needs. Each is listed in the README."""
    # Three doses and measles are four visits, so the postnatal stage must repeat.
    stage = objects["programStages"]["ZzYYXq4fJie"]
    stage.update(repeatable=True, autoGenerateEvent=False)
    # Stock is reported by facility. Sierra Leone splits it by donor project.
    objects["dataSets"]["TuL8IOPzpHh"]["categoryCombo"] = {"id": "bjDvmb4bfuf"}
    for dataset in objects["dataSets"].values():
        dataset["timelyDays"] = 10
        dataset["openFuturePeriods"] = 0
    for attribute in objects["trackedEntityAttributes"].values():
        # Record numbers are supplied by the generator and stay the same.
        if attribute["id"] == "lZGmxYbs97q":
            attribute["generated"] = False
            attribute.pop("pattern", None)
            attribute.pop("textPattern", None)
    # One indicator is split by gender, which no kept dataset uses.
    for indicator in objects["programIndicators"].values():
        indicator["categoryCombo"] = {"id": "bjDvmb4bfuf"}
        indicator.pop("categoryMappingIds", None)
    # This rule demands phone numbers that contain 555.
    drop = {
        r["id"]
        for r in objects["programRules"].values()
        if r["name"] == "Check mobile number"
    }
    for key in drop:
        del objects["programRules"][key]
    for key, action in list(objects["programRuleActions"].items()):
        if action["programRule"]["id"] in drop:
            del objects["programRuleActions"][key]


def usable(expression, known):
    """True when every id in an indicator formula is part of the reused set."""
    return all(
        part in known
        for part in re.findall(r"\b[A-Za-z][A-Za-z0-9]{10}\b", expression or "")
        if any(c.isupper() for c in part[1:]) or any(c.isdigit() for c in part)
    )


def build(folder):
    objects = {kind: {} for kind in KEPT}
    for path in sorted(folder.glob("*.json")):
        source = json.loads(path.read_text(encoding="utf-8"))
        for kind in KEPT:
            for item in source.get(kind, []):
                objects[kind].setdefault(item["id"], clean(item))
    for kind in KEPT:
        for key in BUILT_IN & objects[kind].keys():
            del objects[kind][key]
    adapt(objects)

    known = {k for group in objects.values() for k in group} | BUILT_IN
    known |= {"oRVt7g429ZO"}
    for kind, fields in (
        ("indicators", ("numerator", "denominator")),
        ("programIndicators", ("expression", "filter")),
    ):
        for key, item in list(objects[kind].items()):
            misleading = key in BY_PLACE_OF_SERVICE
            if misleading or not all(usable(item.get(f), known) for f in fields):
                del objects[kind][key]
    # Legend sets travel only with the objects that use them.
    rest = json.dumps(
        {k: list(v.values()) for k, v in objects.items() if k != "legendSets"}
    )
    for key in list(objects["legendSets"]):
        if key not in rest:
            del objects["legendSets"][key]
    known = {k for group in objects.values() for k in group}
    for dataset in objects["dataSets"].values():
        dataset["indicators"] = [i for i in dataset["indicators"] if i["id"] in known]

    for kind, group in objects.items():
        for item in group.values():
            if kind in WITH_DATA:
                item["sharing"] = {"public": "rwrw----", "users": {}, "userGroups": {}}
            elif kind in SHARED or "name" in item:
                item["sharing"] = {"public": "rw------", "users": {}, "userGroups": {}}
    return {
        kind: sorted(group.values(), key=lambda o: o["id"])
        for kind, group in objects.items()
        if group
    }


if __name__ == "__main__":
    result = build(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(
        json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print({kind: len(items) for kind, items in result.items()})
