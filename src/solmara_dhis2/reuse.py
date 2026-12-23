"""Clean the whole Sierra Leone demo metadata and move it to Solmara.

The input is one metadata export of the demo. The output holds definitions, saved
charts, maps and dashboards. It holds no people, no real places and no data values.

Usage: python -m solmara_dhis2.reuse <export.json> metadata/reused.json
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

from solmara_dhis2 import hierarchy, swap

# Whole kinds that cannot work in Solmara, with the reason for each.
DROPPED_KINDS = {
    "users": "People. A new server has its own administrator.",
    "userGroups": "Groups of those people.",
    "userRoles": "Roles of those people. The administrator role is built in.",
    "organisationUnits": "Replaced by the Solmara hierarchy.",
    "organisationUnitGroups": "Replaced by Solmara groups with the same ids.",
    "organisationUnitGroupSets": "Replaced by Solmara group sets with the same ids.",
    "organisationUnitLevels": "Replaced. A chiefdom is now a commune.",
    "externalMapLayers": "Background maps of the real world. Solmara is not on them.",
    "programNotificationTemplates": "Messages to the removed people.",
    "validationNotificationTemplates": "Messages to the removed people.",
    "pushAnalysis": "A mailing to the removed people.",
    "documents": "Uploaded files and links to outside websites.",
}
DROPPED_OBJECTS = {
    "Nearby household investigation": "A stage that belongs to no programme.",
    "Index case : false": "A rule that only hides the stage above.",
    "Check mobile number": "A rule that accepts only phone numbers with 555.",
    "Info Videos": "A dashboard of outside videos. Their app is not part of DHIS2.",
    "Top Contacts": "A dashboard of lists of the removed people.",
}
# Dashboard items that show removed people or files, need an app that DHIS2 does not
# ship, or never had any content.
DEAD_ITEMS = {"USERS", "RESOURCES", "APP", None}
# Satellites see open sea where Solmara is, and outside map tiles do too.
REAL_WORLD_LAYERS = {"external", "earthEngine"}
PRIVATE = {
    "created", "lastUpdated", "createdBy", "lastUpdatedBy", "user", "sharing",
    "access", "favorite", "favorites", "href", "interpretations", "subscribers",
    "publicAccess", "externalAccess", "userGroupAccesses", "userAccesses",
    "notificationTemplates", "notificationRecipients", "relatedProgram",
    "userGroup", "users", "userGroups", "parentGraphMap", "metaData",
    # The view of a map follows its content, so no old coordinate is needed.
    "longitude", "latitude", "zoom",
}  # fmt: skip
COMPUTED = re.compile(
    r"display(Name|ShortName|FormName|Description|Title|Subtitle|"
    r"(Nume|Denomi)n?ratorDescription|Instruction|\w*Label)$"
)
WITH_DATA = {"dataSets", "programs", "programStages", "trackedEntityTypes"}
# Forms and programmes filled for the whole country.
CHILD_HEALTH, REPRODUCTIVE = "BfMAe6Itzgt", "QX4ZTUbOt3a"
MORBIDITY = "eZDhcZi6FLP"
NATIONAL = {
    CHILD_HEALTH, REPRODUCTIVE, "aLpVgfXiz0f", "TuL8IOPzpHh", "Nyh6laLdBEJ",
    "N4fIX1HL3TQ", "IpHINAT79UW", "WSGAb5XwJ3Y", "VBqh0ynB2wv",
}  # fmt: skip
# Malaria cases, measles doses given, and measles vaccine in stock, received, used
# and lost.
ZERO_COUNTS = (
    "vq2qO3eTrNi", "YtbsuPPo010", "vEAo4KwsAzl", "XNrjXqZrHD8", "lVknokmR4Ip",
    "FvKdfA2SuWI",
)  # fmt: skip
# DHIS2 creates these four itself, with the same ids everywhere.
BUILT_IN = {"bjDvmb4bfuf", "HllvX50cXC0", "xYerKDKCefk", "GLevLNI9wkl"}
SAVED_ITEMS = (
    "visualization",
    "eventVisualization",
    "eventChart",
    "eventReport",
    "map",
)


def clean(value):
    if isinstance(value, dict):
        return {
            k: clean(v)
            for k, v in value.items()
            if k not in PRIVATE and not COMPUTED.match(k)
        }
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def adapt(objects):
    """Make the few changes Solmara needs. Each is listed in the README."""
    # Three doses and measles are four visits, so the postnatal stage must repeat.
    objects["programStages"]["ZzYYXq4fJie"].update(
        repeatable=True, autoGenerateEvent=False
    )
    # Stock is reported by facility. Sierra Leone splits it by donor project.
    objects["dataSets"]["TuL8IOPzpHh"]["categoryCombo"] = {"id": "bjDvmb4bfuf"}
    for key in (CHILD_HEALTH, REPRODUCTIVE, MORBIDITY):
        objects["dataSets"][key].update(timelyDays=10, openFuturePeriods=0)
    # An empty fridge and a week without malaria are findings, not gaps.
    for key in ZERO_COUNTS:
        objects["dataElements"][key]["zeroIsSignificant"] = True
    # Record numbers are supplied by the generator and stay the same.
    number = objects["trackedEntityAttributes"]["lZGmxYbs97q"]
    number["generated"] = False
    number.pop("pattern", None)
    number.pop("textPattern", None)
    repair_rule_actions(objects)
    drop_misplaced_attributes(objects)
    for dashboard in objects["dashboards"].values():
        dashboard["dashboardItems"] = [
            i for i in dashboard["dashboardItems"] if i.get("type") not in DEAD_ITEMS
        ]
    for key, saved in list(objects["maps"].items()):
        saved["basemap"] = "none"
        saved["mapViews"] = [
            v for v in saved["mapViews"] if v["layer"] not in REAL_WORLD_LAYERS
        ]
        if not saved["mapViews"]:
            del objects["maps"][key]


def repair_rule_actions(objects):
    """Four actions hide fields that no form has, and one names a section by mistake.

    The demo database holds them, but DHIS2 refuses to import them.
    """
    fields = {
        row["dataElement"]["id"]
        for stage in objects["programStages"].values()
        for row in stage["programStageDataElements"]
    }
    for key, action in list(objects["programRuleActions"].items()):
        if action["programRuleActionType"] == "HIDEPROGRAMSTAGE":
            action.pop("programStageSection", None)
        field = action.get("dataElement", {}).get("id")
        if field and field not in fields:
            del objects["programRuleActions"][key]


def drop_misplaced_attributes(objects):
    """Codes that are defined for places only, but stored on data elements."""
    places_only = {
        key
        for key, a in objects["attributes"].items()
        if set(a.get("objectTypes", [])) <= {"ORGANISATION_UNIT"}
    }
    for group in objects.values():
        for item in group.values():
            if item.get("attributeValues"):
                item["attributeValues"] = [
                    v
                    for v in item["attributeValues"]
                    if v["attribute"]["id"] not in places_only
                ]


def defined(value, found):
    """Collect the id of every object that is described, not only referred to."""
    if isinstance(value, dict):
        if "id" in value and len(value) > 1:
            found.add(value["id"])
        for v in value.values():
            defined(v, found)
    elif isinstance(value, list):
        for v in value:
            defined(v, found)
    return found


def prune(value, known, lost):
    """Take out references to objects that are gone, and note each one."""

    def gone(item):
        missing = (
            isinstance(item, dict) and set(item) == {"id"} and item["id"] not in known
        )
        if missing:
            lost[item["id"]] += 1
        return missing

    if isinstance(value, dict):
        return {k: prune(v, known, lost) for k, v in value.items() if not gone(v)}
    if isinstance(value, list):
        kept = []
        for item in value:
            if gone(item):
                continue
            if isinstance(item, dict):
                saved = [item[f] for f in SAVED_ITEMS if f in item]
                if any(gone(s) for s in saved):
                    continue
            kept.append(prune(item, known, lost))
        return kept
    return value


def build(source):
    swapper = swap.Swapper(swap.mapping())
    objects = {}
    for kind, items in source.items():
        if kind in DROPPED_KINDS or not isinstance(items, list):
            continue
        objects[kind] = {
            i["id"]: swapper.swap(clean(i))
            for i in items
            if i["id"] not in BUILT_IN and i.get("name") not in DROPPED_OBJECTS
        }
    adapt(objects)
    known = BUILT_IN | defined(hierarchy.build(), set())
    known = defined([list(group.values()) for group in objects.values()], known)
    lost = Counter()
    objects = {
        kind: {k: prune(v, known, lost) for k, v in group.items()}
        for kind, group in objects.items()
    }
    # An action without its rule does nothing.
    objects["programRuleActions"] = {
        k: a for k, a in objects["programRuleActions"].items() if "programRule" in a
    }
    for kind, group in objects.items():
        public = "rwrw----" if kind in WITH_DATA else "rw------"
        for item in group.values():
            if "name" in item:
                item["sharing"] = {"public": public, "users": {}, "userGroups": {}}
    result = {
        kind: sorted(group.values(), key=lambda o: o["id"])
        for kind, group in sorted(objects.items())
        if group
    }
    return result, lost


if __name__ == "__main__":
    export = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result, lost = build(export)
    Path(sys.argv[2]).write_text(
        json.dumps(result, ensure_ascii=False, indent=0, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print({kind: len(items) for kind, items in result.items()})
    print("references removed:", dict(lost))
