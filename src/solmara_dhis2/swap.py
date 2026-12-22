"""Point every place in the Sierra Leone demo metadata at a place in Solmara.

Usage: python -m solmara_dhis2.swap mapping <places.csv> mapping/places.csv
       python -m solmara_dhis2.swap metadata <export.json> build/swapped.json
"""

import csv
import re
import sys
from collections import Counter
from pathlib import Path

from solmara_dhis2 import atlas, hierarchy

MAPPING = Path(__file__).resolve().parents[2] / "mapping/places.csv"
ROOT = hierarchy.ROOT_ID
# Chosen for likeness: the capital, the islands, and the district with most saved
# objects for the one with the most detailed data. The others pair by size.
DISTRICTS = {
    "Western Area": "XS-0402", "Bonthe": "XS-0303", "Bo": "XS-0202",
    "Kenema": "XS-0401", "Port Loko": "XS-0403", "Bombali": "XS-0201",
    "Moyamba": "XS-0203", "Tonkolili": "XS-0102", "Kono": "XS-0302",
    "Kailahun": "XS-0301", "Koinadugu": "XS-0103", "Pujehun": "XS-0101",
    "Kambia": "XS-0102",
}  # fmt: skip
TYPES = {
    "Hospital": {"referral-hospital", "district-hospital"},
    "CHC": {"health-centre"},
}
# Facility types that Solmara does not separate become nursing stations.
GROUPS = {
    "uYxK4wmcPqA": "EYbopBOJWsW",  # CHP
    "RXL3lPSK8oG": "EYbopBOJWsW",  # Clinic
}


def build_mapping(old):
    """One Solmara place for each Sierra Leone place, as evenly as possible."""
    areas = {}
    for level in (2, 3):
        for f in atlas.geojson(f"data/administrative/solmara-adm{level}.geojson"):
            p = f["properties"]
            areas[p["admin_code"]] = (p[f"adm{level}_name"], p["parent_code"])
    facilities = atlas.table("data/health/facilities.csv")
    names = {f["id"]: f["name"] for f in facilities} | {
        code: name for code, (name, _) in areas.items()
    }
    names["XS"] = "Solmara"
    used, target, result = Counter(), {}, []
    for row in sorted(old, key=lambda r: (int(r["level"]), r["name"], r["uid"])):
        level = int(row["level"])
        if level == 1:
            code = "XS"
        elif level == 2:
            code = DISTRICTS[row["name"]]
        elif level == 3:
            inside = [c for c, (_, up) in areas.items() if up == target[row["parent"]]]
            code = min(inside, key=lambda c: (used[c], c))
        else:
            commune = target[row["parent"]]
            wanted = TYPES.get(row["type"], {"nursing-station"})
            local = [f for f in facilities if f["districtCode"] == commune[:7]]
            local = [f for f in local if f["level"] in wanted] or local
            code = min(
                local,
                key=lambda f: (used[f["id"]], f["communeCode"] != commune, f["id"]),
            )["id"]
        used[code] += 1
        target[row["uid"]] = code
        new = hierarchy.facility_id(code) if level == 4 else hierarchy.area_id(code)
        result.append(
            {
                "oldId": row["uid"],
                "oldName": row["name"],
                "level": level,
                "newId": new,
                "atlasCode": code,
                "newName": names[code],
            }
        )
    return result


def mapping():
    with MAPPING.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


TEXT = {
    "name", "shortName", "description", "displayName", "designContent", "htmlCode", "text", "title",
    "subtitle", "value", "formName", "numeratorDescription",
    "denominatorDescription", "instruction", "successMessage",
}  # fmt: skip


class Swapper:
    """Replaces place ids everywhere and place names in text people read."""

    def __init__(self, rows):
        self.ids = {r["oldId"]: r["newId"] for r in rows} | GROUPS
        self.id_pattern = re.compile(
            r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]{10}(?![A-Za-z0-9])"
        )
        names = {"Sierra Leone": "Solmara", "SL": "Solmara", "Freetown": "Navaro"}
        # Only names that people would read as a place, longest first. A facility
        # called "Clinic" or a chiefdom called "Bo" must not change other words.
        for r in rows:
            if len(r["oldName"]) > (3 if int(r["level"]) == 3 else 2):
                names.setdefault(r["oldName"], r["newName"])
        names.setdefault("Bo", "Marindi")
        # Two saved charts shorten the name of this health centre.
        names.setdefault("Ngelehun", "Varen Orchard")
        ordered = sorted(names, key=len, reverse=True)
        self.names = names
        self.name_pattern = re.compile(
            r"(?<![\w-])(" + "|".join(map(re.escape, ordered)) + r")(?![\w-])"
        )

    def identifiers(self, text):
        return self.id_pattern.sub(lambda m: self.ids.get(m[0], m[0]), text)

    def words(self, text):
        text = self.name_pattern.sub(lambda m: self.names[m[0]], text)
        text = re.sub(r"\bChiefdoms\b", "Communes", text)
        text = re.sub(r"\bchiefdoms\b", "communes", text)
        text = re.sub(r"\bChiefdom\b", "Commune", text)
        return re.sub(r"\bchiefdom\b", "commune", text)

    def swap(self, value, field=""):
        if isinstance(value, dict):
            return {k: self.swap(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return self.once([self.swap(v, field) for v in value])
        if isinstance(value, str):
            value = self.identifiers(value)
            return self.words(value) if field in TEXT else value
        return value

    @staticmethod
    def once(items):
        """Several old places can become one new place. Keep it once."""
        seen, result = set(), []
        for item in items:
            is_reference = isinstance(item, dict) and "id" in item
            key = item["id"] if is_reference else None
            if key and key in seen:
                continue
            seen.add(key)
            result.append(item)
        return result


if __name__ == "__main__":
    action, source, output = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    if action == "mapping":
        with source.open(encoding="utf-8", newline="") as file:
            rows = build_mapping(list(csv.DictReader(file)))
        with output.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(len(rows), "places,", len({r["newId"] for r in rows}), "in Solmara")
