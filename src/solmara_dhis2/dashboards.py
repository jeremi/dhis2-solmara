"""Saved charts, maps and dashboards for the stories, in the form the API accepts."""

from solmara_dhis2 import additions
from solmara_dhis2.hierarchy import GROUPS, ROOT_ID, SETS, area_id, facility_id
from solmara_dhis2.uid import uid

PUBLIC = {"public": "r-------", "users": {}, "userGroups": {}}
ANC1, ANC1_COVERAGE, ANC4_COVERAGE = "fbfJHSPpUQD", "Uvn6LCg7dVU", "AUqdhY4mpvp"
PENTA3, MEASLES_COVERAGE = "tUIlpyeeX9N", "FbKK4ofIv5R"
MEASLES, MEASLES_STOCK = "YtbsuPPo010", "loEBZlcsTlx"
MALARIA, MIDWIVES = "vq2qO3eTrNi", "OKj6vV8hmTP"
PENTA_DOSES = ("fClA2Erf6IO", "I78gJm4KBo7", "n6aMJNLdvep")
MARINDI, CARROWEN = area_id("XS-0202"), area_id("XS-0303")
PYR = area_id("XS-030310")
# Percent of facilities with reliable power, running water and internet.
BASICS = ("DwEVHQvMnDZ", "vEBapQFZ1AA", "v27b2y9kKh7")
ZONE_SET = SETS["zone"][0]
ZONES = [uid("group", f"{kind}/{code}") for kind, code in GROUPS if kind == "zone"]
COMMUNES, DISTRICTS, FACILITIES = "LEVEL-3", "LEVEL-2", "LEVEL-4"
OUTBREAK = [f"2026W{n}" for n in range(6, 19)]


def months(year, first=1, last=12):
    return [f"{year}{m:02}" for m in range(first, last + 1)]


def axis(name, items):
    return {"dimension": name, "items": [{"id": i} for i in items]}


def chart(key, name, kind, note, columns, rows, filters, **options):
    return {
        "id": uid("visualization", key),
        "name": name,
        "description": note,
        "type": kind,
        "columns": [axis(*a) for a in columns],
        "rows": [axis(*a) for a in rows],
        "filters": [axis(*a) for a in filters],
        "sharing": PUBLIC,
        "showData": False,
        "digitGroupSeparator": "SPACE",
        **options,
    }


def visualizations():
    return [
        chart(
            "fever-district", "Malaria in Marindi, whole district by week", "LINE",
            "The line rises in March. It does not say where or why.",
            [("dx", [MALARIA])], [("pe", OUTBREAK)], [("ou", [MARINDI])],
        ),
        chart(
            "fever-communes", "Malaria per 1,000 residents, by commune and week",
            "PIVOT_TABLE", "Red means two or more cases per 1,000 residents.",
            [("pe", OUTBREAK)], [("ou", [MARINDI, COMMUNES])],
            [("dx", [additions.INCIDENCE])],
            legend={
                "strategy": "FIXED", "style": "FILL", "showKey": True,
                "set": {"id": additions.ALERT_COLOURS},
            },
        ),
        chart(
            "typing-district", "First antenatal visits in Marindi, 2025", "COLUMN",
            "September is higher than every other month.",
            [("dx", [ANC1])], [("pe", months(2025))], [("ou", [MARINDI])],
        ),
        chart(
            "typing-facilities", "First antenatal visits by facility, September 2025",
            "COLUMN", "One facility stands far above the others.",
            [("dx", [ANC1])], [("ou", [MARINDI, FACILITIES])], [("pe", ["202509"])],
            sortOrder=1, showData=True,
        ),
        chart(
            "typing-odrena", "First antenatal visits in Odrena, 2025", "COLUMN",
            "The same facility, month by month.",
            [("dx", [ANC1])], [("pe", months(2025))], [("ou", [facility_id("HF-085")])],
            showData=True,
        ),
        chart(
            "ferry-doses", "Combined vaccine doses on Pyr by month", "STACKED_COLUMN",
            "Supply crossings failed from January to March 2026.",
            [("dx", PENTA_DOSES)], [("pe", months(2025, 7) + months(2026, 1, 8))],
            [("ou", [PYR])],
        ),
        chart(
            "fridge-stock", "Fenyr: measles vaccine in stock and doses given", "LINE",
            "In August the stock was low and an order followed. In October none did.",
            [("dx", [MEASLES_STOCK, MEASLES])],
            [("pe", months(2025, 7) + months(2026, 1, 6))],
            [("ou", [facility_id("HF-055")])],
            axes=[{
                "index": 0, "type": "RANGE", "minValue": 0,
                "targetLine": {"value": 11, "title": {"text": "Reorder level: 11"}},
            }],
        ),
        chart(
            "storm-on-time", "Child health reports on time, by district", "COLUMN",
            "January, February and March 2025. The cyclone passed on 11 February.",
            [("pe", ["202501", "202502", "202503"])], [("ou", [ROOT_ID, DISTRICTS])],
            [("dx", ["BfMAe6Itzgt.REPORTING_RATE_ON_TIME"])],
        ),
        chart(
            "storm-arrived", "Child health reports received in the end, February 2025",
            "COLUMN", "Late reports have arrived. The gap that remains is closed "
            "facilities and reports that never came.",
            [("dx", ["BfMAe6Itzgt.REPORTING_RATE_ON_TIME",
                     "BfMAe6Itzgt.REPORTING_RATE"])],
            [("ou", [ROOT_ID, DISTRICTS])], [("pe", ["202502"])],
        ),
        chart(
            "midwife-choice", "Three districts, one midwife, 2025", "PIVOT_TABLE",
            "Each district comes first on one measure.",
            [("dx", [additions.BIRTHS, MIDWIVES, additions.BIRTHS_PER_MIDWIFE,
                     additions.TRIP])],
            [("ou", [area_id(c) for c in ("XS-0103", "XS-0302", "XS-0303")])],
            [("pe", ["2025"])],
        ),
        chart(
            "national-coverage", "Coverage by district, 2025", "PIVOT_TABLE",
            "Percent of women and children reached.",
            [("dx", [ANC1_COVERAGE, ANC4_COVERAGE, PENTA3, MEASLES_COVERAGE])],
            [("ou", [ROOT_ID, DISTRICTS])], [("pe", ["2025"])],
        ),
        chart(
            "network-districts", "Beds, power, water and internet by district, 2026",
            "PIVOT_TABLE", "Percent of facilities, and beds for overnight patients.",
            [("dx", [additions.BEDS, additions.BEDS_PER_1000, *BASICS])],
            [("ou", [ROOT_ID, DISTRICTS])], [("pe", ["2026"])],
        ),
        chart(
            "network-zones", "Power, water and internet by zone, 2026", "COLUMN",
            "The highlands and the outer islands are the least connected.",
            [("dx", BASICS)], [(ZONE_SET, ZONES)],
            [("pe", ["2026"]), ("ou", [ROOT_ID])],
        ),
    ]  # fmt: skip


def view(layer, item, period, units, **options):
    return {
        "layer": layer,
        "columns": [axis("dx", [item])],
        "rows": [axis("ou", units)],
        "filters": [axis("pe", [period])],
        "opacity": 0.85,
        "renderingStrategy": "SINGLE",
        **options,
    }


def map_of(key, name, note, view_):
    return {
        "id": uid("map", key),
        "name": name,
        "description": note,
        "basemap": "none",
        "sharing": PUBLIC,
        "mapViews": [view_],
    }


def maps():
    even = {
        "classes": 5,
        "method": 2,
        "colorScale": "#edf8fb,#b2e2e2,#66c2a4,#2ca25f,#006d2c",
    }
    return [
        map_of(
            "fever", "Malaria per 1,000 residents, week of 23 March 2026",
            "One commune by the lake is above the alert level.",
            view("thematic", additions.INCIDENCE, "2026W13",
                 [MARINDI, COMMUNES],
                 legendSet={"id": additions.ALERT_COLOURS}, labels=True),
        ),
        map_of(
            "penta", "Third vaccine dose, percent of children, 2025",
            "Coverage falls with distance from the towns.",
            view("thematic", PENTA3, "2025", [ROOT_ID, DISTRICTS],
                 labels=True, **even),
        ),
        map_of(
            "network", "Facilities with internet, percent by commune, 2026",
            "White communes have none.",
            view("thematic", BASICS[2], "2026", [ROOT_ID, COMMUNES], **even),
        ),
        map_of(
            "storm", "Reports on time by district, February 2025",
            "The five districts in the path of the cyclone.",
            view("thematic", "BfMAe6Itzgt.REPORTING_RATE_ON_TIME", "202502",
                 [ROOT_ID, DISTRICTS], labels=True, **even),
        ),
    ]  # fmt: skip


# Title, introduction, then the saved items in order. Two fit side by side.
PAGES = (
    ("national", "Solmara 1: The country", ("How far does care reach, and where does it "
     "stop?"), [("MAP", "penta"), ("VISUALIZATION", "national-coverage")]),
    ("fever", "Solmara 2: Fever after the rains", ("Is this the usual rainy season or "
     "something else? Start with the district line, then look commune by commune."),
     [("VISUALIZATION", "fever-district"), ("MAP", "fever"),
      ("VISUALIZATION", "fever-communes")]),
    ("typing", "Solmara 3: Too good to be true", ("Did Odrena really see 130 new "
     "pregnancies in a month?"),
     [("VISUALIZATION", "typing-district"), ("VISUALIZATION", "typing-facilities"),
      ("VISUALIZATION", "typing-odrena")]),
    ("ferry", "Solmara 4: The children the ferry missed", ("Which children on Pyr are "
     "late, and can one visit reach them?"), [("VISUALIZATION", "ferry-doses")]),
    ("fridge", "Solmara 5: The empty fridge", ("When should the order have gone out? "
     "The reorder level is 11 doses."), [("VISUALIZATION", "fridge-stock")]),
    ("storm", "Solmara 6: The storm", "Is a silent facility closed or only late?",
     [("VISUALIZATION", "storm-on-time"), ("MAP", "storm"),
      ("VISUALIZATION", "storm-arrived")]),
    ("midwife", "Solmara 7: Where to put the next midwife", ("One midwife is available. "
     "Which district gets the post?"), [("VISUALIZATION", "midwife-choice")]),
    ("network", "Solmara 8: What the facilities have", ("Where would a tablet or a "
     "vaccine fridge work tomorrow?"),
     [("VISUALIZATION", "network-districts"), ("MAP", "network"),
      ("VISUALIZATION", "network-zones")]),
)  # fmt: skip


def dashboards():
    result = []
    for key, title, question, contents in PAGES:
        items = [
            {
                "id": uid("dashboarditem", f"{key}/text"),
                "type": "TEXT",
                "text": question,
                "x": 0, "y": 0, "width": 60, "height": 3,
            }
        ]  # fmt: skip
        for number, (kind, saved) in enumerate(contents):
            alone = number == len(contents) - 1 and number % 2 == 0
            field = "map" if kind == "MAP" else "visualization"
            items.append(
                {
                    "id": uid("dashboarditem", f"{key}/{saved}"),
                    "type": kind,
                    field: {"id": uid(field, saved)},
                    "x": 30 * (number % 2),
                    "y": 3 + 22 * (number // 2),
                    "width": 60 if alone else 30,
                    "height": 22,
                }
            )
        result.append(
            {
                "id": uid("dashboard", key),
                "name": title,
                "description": question,
                "dashboardItems": items,
                "sharing": PUBLIC,
            }
        )
    return result
