"""Definitions that belong to Solmara: three indicators and a small planning form."""

from collections import defaultdict

from solmara_dhis2 import atlas, world
from solmara_dhis2.uid import uid

DEFAULT_COMBO = "bjDvmb4bfuf"
PUBLIC_READ = {"public": "rw------", "users": {}, "userGroups": {}}
PUBLIC_DATA = {"public": "rwrw----", "users": {}, "userGroups": {}}
PLANNING = uid("dataset", "planning")
# A reused yearly form about each building. Four of its questions have answers.
ASSESSMENT = "V8MHeZHIrcP"
MOTHER_AND_CHILD = "dDrh5UyCyvQ"  # Links the record of a mother to her child.
POWER, WATER, INTERNET = "UMJym1vYPSu", "TLSChlBcw7L", "MJYalhqFsHK"
OTHER_CONTACT = "sPQgYGhXnXI"  # Another way to call for help, such as a radio.
BEDS = uid("dataelement", "beds")
FACILITIES = uid("dataelement", "facilities")
BEDS_PER_1000 = uid("indicator", "beds-per-1000")
BIRTHS = uid("dataelement", "estimated-births")
TRIP = uid("dataelement", "minutes-to-hospital")
INCIDENCE = uid("indicator", "malaria-per-1000")
BIRTHS_PER_MIDWIFE = uid("indicator", "births-per-midwife")
ALERT_COLOURS = uid("legendset", "malaria-alert")


def element(key, name, aggregation, note):
    return {
        "id": key,
        "name": name,
        "shortName": name[:50],
        "description": note,
        "valueType": "INTEGER_ZERO_OR_POSITIVE",
        "domainType": "AGGREGATE",
        "aggregationType": aggregation,
        "zeroIsSignificant": True,
        "categoryCombo": {"id": DEFAULT_COMBO},
        "sharing": PUBLIC_READ,
    }


def indicator(key, name, kind, top, bottom, note, legend=None):
    return {
        "id": key,
        "name": name,
        "shortName": name[:50],
        "description": note,
        "annualized": False,
        "decimals": 1,
        "indicatorType": {"id": kind},
        "numerator": top,
        "numeratorDescription": note,
        "denominator": bottom,
        "denominatorDescription": note,
        "legendSets": [{"id": legend}] if legend else [],
        "sharing": PUBLIC_READ,
    }


def alert_legend():
    steps = (
        (0, 0.5, "Usual", "#e8f0ea"),
        (0.5, 1, "Raised", "#f2d9a0"),
        (1, 2, "Watch", "#e59a4b"),
        (2, 10, "Alert", "#b3261e"),
    )
    return {
        "id": ALERT_COLOURS,
        "name": "Malaria alert (weekly cases per 1,000)",
        "legends": [
            {
                "id": uid("legend", f"malaria/{name}"),
                "name": name,
                "startValue": low,
                "endValue": high,
                "color": colour,
            }
            for low, high, name, colour in steps
        ],
        "sharing": PUBLIC_READ,
    }


def metadata(types):
    """`types` maps the factor of an indicator type to its reused id."""
    births = element(
        BIRTHS, "Estimated births", "SUM", "Yearly planning figure from the atlas."
    )
    trip = element(
        TRIP,
        "Minutes to the nearest hospital, rainy season",
        "MAX",
        "Longest quickest trip from a commune seat, by road, trail and ferry.",
    )
    beds = element(BEDS, "Beds", "SUM", "Beds for patients who stay overnight.")
    beds["aggregationLevels"] = []
    facilities = element(FACILITIES, "Facilities", "SUM", "One for each facility.")
    facilities["aggregationLevels"] = []
    return {
        "dataElements": [births, trip, beds, facilities],
        "legendSets": [alert_legend()],
        "indicators": [
            indicator(
                INCIDENCE,
                "Malaria cases per 1,000 residents",
                types[1000],
                "#{vq2qO3eTrNi}",
                "#{WUg3MYWQ7pt}",
                "Confirmed cases in the period divided by all residents.",
                ALERT_COLOURS,
            ),
            indicator(
                BIRTHS_PER_MIDWIFE,
                "Estimated births per midwife",
                types[1],
                f"#{{{BIRTHS}}}",
                "#{OKj6vV8hmTP}",
                "Estimated births in the year divided by midwives on salary.",
            ),
            indicator(
                BEDS_PER_1000,
                "Beds per 1,000 residents",
                types[1000],
                f"#{{{BEDS}}}",
                "#{WUg3MYWQ7pt}",
                "Beds divided by all residents.",
            ),
        ],
        "dataSets": [
            {
                "id": PLANNING,
                "name": "Planning figures",
                "shortName": "Planning figures",
                "periodType": "Yearly",
                "categoryCombo": {"id": DEFAULT_COMBO},
                "openFuturePeriods": 1,
                "dataSetElements": [
                    {"dataSet": {"id": PLANNING}, "dataElement": {"id": key}}
                    for key in (BIRTHS, TRIP, BEDS, FACILITIES)
                ],
                "sharing": PUBLIC_DATA,
            }
        ],
    }


def infrastructure_values():
    """(dataset, element, year, facility, value). A box left empty means no."""
    for r in atlas.table("data/health/infrastructure.csv"):
        for year in world.YEARS:
            for element, yes in (
                (POWER, r["reliablePower"] == "yes"),
                (WATER, r["runningWater"] == "yes"),
                (INTERNET, r["connection"] == "fixed"),
                (OTHER_CONTACT, r["connection"] == "offline-radio"),
            ):
                if yes:
                    yield ASSESSMENT, element, str(year), r["facilityId"], "true"
            yield PLANNING, FACILITIES, str(year), r["facilityId"], 1
            if int(r["beds"]):
                yield PLANNING, BEDS, str(year), r["facilityId"], int(r["beds"])


def planning_values():
    """(element, year, facility, value) for each first-line facility."""
    trips = defaultdict(int)
    places = {
        p["place_id"]: p["commune_code"]
        for p in atlas.table("data/administrative/solmara-gazetteer.csv")
    }
    for r in atlas.table("data/health/hospital-access.csv"):
        if (r["season"], r["mode"]) == ("rainy", "mixed") and r["minutes"]:
            trips[places[r["settlementId"]]] = int(r["minutes"])
    for year in world.YEARS:
        for facility, births in world.births_by_facility(year).items():
            yield BIRTHS, str(year), facility, births
            commune = world.facilities()[facility].commune
            if commune in trips:
                yield TRIP, str(year), facility, trips[commune]
