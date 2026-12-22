"""Turn the atlas areas and facilities into DHIS2 organisation unit metadata.

Usage: python -m solmara_dhis2.hierarchy build/hierarchy.json
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

from solmara_dhis2 import atlas
from solmara_dhis2.uid import uid

# The country keeps the id of the Sierra Leone root, so saved charts and maps that
# name only the country keep working. Two countries never share one database.
ROOT_ID = "ImspTQPwCqd"
AREA_OPENED = "1950-01-01"
PUBLIC_ACCESS = {"public": "rw------", "users": {}, "userGroups": {}}
FACILITY_TYPES = {
    "referral-hospital": "hospital",
    "district-hospital": "hospital",
    "health-centre": "health-centre",
    "nursing-station": "nursing-station",
}
URBAN = {"port-city", "market-town", "town"}
# Three reused group sets and one reused group keep their demo ids. The indicators
# on electricity, water and internet refer to the group of public facilities.
SETS = {
    "province": ("uIuxlbV1vRT", "Province", "Province"),
    "type": ("J5jldMd8OHv", "Facility Type", "Type d’établissement"),
    "ownership": ("Bpx0589u8y0", "Facility Ownership", "Propriétaire"),
    "location": ("Cbuj0VCyDjL", "Location Rural/Urban", "Milieu rural ou urbain"),
    "zone": (uid("groupset", "zone"), "Development zone", "Zone de développement"),
}
GROUPS = {
    ("type", "hospital"): ("Hospital", "Hôpital"),
    ("type", "health-centre"): ("Health centre", "Centre de santé"),
    ("type", "nursing-station"): ("Nursing station", "Poste infirmier"),
    ("ownership", "public"): ("Public facilities", "Établissements publics"),
    ("location", "urban"): ("Urban", "Urbain"),
    ("location", "rural"): ("Rural", "Rural"),
    ("zone", "metropolitan"): ("Metropolitan", "Métropole"),
    ("zone", "industrial-port"): ("Industrial port", "Port industriel"),
    ("zone", "peri-urban"): ("Peri-urban", "Périurbain"),
    ("zone", "market-town"): ("Market town", "Bourg marchand"),
    ("zone", "irrigated-farming"): ("Irrigated farming", "Agriculture irriguée"),
    ("zone", "coastal-fishing"): ("Coastal fishing", "Pêche côtière"),
    ("zone", "rural-smallholder"): ("Rural smallholder", "Petite agriculture"),
    ("zone", "outer-island"): ("Outer island", "Île éloignée"),
    ("zone", "remote-highland"): ("Remote highland", "Hautes terres isolées"),
}
# Groups with the same meaning in both countries keep the demo id, so saved charts
# that name a group still work. The four areas become the four provinces.
KEPT_GROUP_IDS = {
    ("ownership", "public"): "oRVt7g429ZO",
    ("type", "hospital"): "tDZVQ1WtwpA",
    ("type", "health-centre"): "CXw2yu5fodb",
    ("type", "nursing-station"): "EYbopBOJWsW",
    ("location", "urban"): "f25dqv3Y7Z0",
    ("location", "rural"): "GGghZsfu7qV",
    ("province", "XS-01"): "J40PpdN4Wkk",
    ("province", "XS-02"): "jqBqIXoXpfy",
    ("province", "XS-03"): "nlX2VoouN63",
    ("province", "XS-04"): "b0EsAxm8Nge",
}
LEVEL_GROUPS = {0: "RpbiCJpIYEj", 2: "w1Atoz18PCL", 3: "gzcv65VyaGq"}
LEVELS = (
    (1, "Country", "Pays"),
    (2, "District", "District"),
    (3, "Commune", "Commune"),
    (4, "Facility", "Établissement de santé"),
)


def area_id(code):
    return ROOT_ID if code == "XS" else uid("area", code)


def facility_id(code):
    return uid("facility", code)


def facility_ids():
    return {facility_id(f["id"]) for f in atlas.table("data/health/facilities.csv")}


def french(name):
    return [{"property": "NAME", "locale": "fr", "value": name}]


def build():
    units, provinces, members = [], {}, defaultdict(list)
    for level in (0, 1, 2, 3):
        for f in atlas.geojson(f"data/administrative/solmara-adm{level}.geojson"):
            p = f["properties"]
            code = p["admin_code"]
            if level == 1:
                provinces[code] = p["adm1_name"]
                continue
            unit = {
                "id": area_id(code),
                "code": code,
                "name": "Solmara" if level == 0 else p[f"adm{level}_name"],
                "openingDate": AREA_OPENED,
                "geometry": f["geometry"],
            }
            unit["shortName"] = unit["name"]
            if level == 2:
                unit["parent"] = {"id": ROOT_ID}
                members["province", p["parent_code"]].append(unit["id"])
            elif level == 3:
                unit["parent"] = {"id": area_id(p["parent_code"])}
            units.append(unit)
            members["level", level].append(unit["id"])

    places = {
        p["place_id"]: p
        for p in atlas.table("data/administrative/solmara-gazetteer.csv")
    }
    for f in atlas.table("data/health/facilities.csv"):
        place = places[f["settlementId"]]
        key = facility_id(f["id"])
        units.append(
            {
                "id": key,
                "code": f["id"],
                "name": f["name"],
                "shortName": f["name"],
                "openingDate": f"{f['openingYear']}-01-01",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(f["longitude"]), float(f["latitude"])],
                },
                "parent": {"id": area_id(f["communeCode"])},
            }
        )
        members["type", FACILITY_TYPES[f["level"]]].append(key)
        members["ownership", "public"].append(key)
        location = "urban" if place["place_type"] in URBAN else "rural"
        members["location", location].append(key)
        members["zone", place["zone"]].append(key)

    names = {("province", c): (n, n) for c, n in provinces.items()} | GROUPS
    groups, sets = [], []
    for kind, (set_id, name, french_name) in SETS.items():
        inside = []
        for (group_kind, code), (label, french_label) in names.items():
            if group_kind != kind:
                continue
            key = KEPT_GROUP_IDS.get((kind, code), uid("group", f"{kind}/{code}"))
            inside.append({"id": key})
            groups.append(
                {
                    "id": key,
                    "code": f"SOLMARA_{kind}_{code}".upper().replace("-", "_"),
                    "name": label,
                    "shortName": label,
                    "translations": french(french_label),
                    "organisationUnits": [{"id": m} for m in members[kind, code]],
                    "sharing": PUBLIC_ACCESS,
                }
            )
        sets.append(
            {
                "id": set_id,
                "name": name,
                "shortName": name,
                "code": f"SOLMARA_{kind}".upper(),
                "translations": french(french_name),
                "compulsory": False,
                "dataDimension": True,
                "includeSubhierarchyInAnalytics": kind == "province",
                "organisationUnitGroups": inside,
                "sharing": PUBLIC_ACCESS,
            }
        )
    for level, (_, label, french_label) in zip(LEVEL_GROUPS, LEVELS, strict=False):
        groups.append(
            {
                "id": LEVEL_GROUPS[level],
                "code": f"SOLMARA_{label}".upper(),
                "name": label,
                "shortName": label,
                "translations": french(french_label),
                "organisationUnits": [{"id": m} for m in members["level", level]],
                "sharing": PUBLIC_ACCESS,
            }
        )
    levels = [
        {
            "id": uid("level", str(n)),
            "level": n,
            "name": name,
            "translations": french(french_name),
        }
        for n, name, french_name in LEVELS
    ]
    return {
        "organisationUnitLevels": levels,
        "organisationUnits": units,
        "organisationUnitGroups": groups,
        "organisationUnitGroupSets": sets,
    }


def write(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(build(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    write(Path(sys.argv[1]))
