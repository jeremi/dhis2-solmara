"""Load Solmara into an empty local DHIS2. Running it again updates the same objects.

Usage: python -m solmara_dhis2.load build [step ...]
Steps: metadata values records analytics dashboards. The default is all of them.
Set DHIS2_URL, DHIS2_USER and DHIS2_PASSWORD to use another local server.
"""

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from solmara_dhis2 import dashboards
from solmara_dhis2.hierarchy import ROOT_ID

URL = os.environ.get("DHIS2_URL", "http://127.0.0.1:8085")
USER = os.environ.get("DHIS2_USER", "admin")
PASSWORD = os.environ.get("DHIS2_PASSWORD", "district")
# DHIS2 checks some references against what is already stored, so the metadata goes
# in this order: places, custom attributes, forms, saved charts, then dashboards.
SAVED = {"visualizations", "eventVisualizations"}
LAST = {
    "dashboards",
    "relationshipTypes",
    "reports",
    "programStageWorkingLists",
}
HIERARCHY = {
    "organisationUnits",
    "organisationUnitLevels",
    "organisationUnitGroups",
    "organisationUnitGroupSets",
}


def call(method, path, body=None):
    token = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
    request = urllib.request.Request(
        f"{URL}/api/{path}",
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Basic {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=1800) as response:
            text = response.read()
            return response.status, json.loads(text) if text else {}
    except urllib.error.HTTPError as error:
        text = error.read().decode(errors="replace")
        try:
            return error.code, json.loads(text)
        except json.JSONDecodeError:
            return error.code, {"message": text[:500]}


def problems(report):
    """Every message in an import report, whatever its shape."""
    found = []
    if isinstance(report, dict):
        if "message" in report and ("errorCode" in report or "warningCode" in report):
            found.append(f"{report.get('errorCode')} {report['message']}")
        for value in report.values():
            found += problems(value)
    elif isinstance(report, list):
        for value in report:
            found += problems(value)
    return found


def send(method, path, body=None):
    """Call the API and stop with the server's own words if it refuses."""
    status, reply = call(method, path, body)
    said = reply.get("status") if isinstance(reply, dict) else None
    if status >= 300 or said in {"ERROR", "WARNING"}:
        details = problems(reply) or [json.dumps(reply)[:1500]]
        raise SystemExit(
            f"{method} {path}: {status}\n" + "\n".join(sorted(set(details))[:40])
        )
    return reply


def data_ids(view):
    """The ids of what a map layer shows, as the analytics API spells them."""
    for item in view.get("dataDimensionItems", []):
        kind = item["dataDimensionItemType"]
        if kind == "REPORTING_RATE":
            rate = item["reportingRate"]
            yield f"{rate['dataSet']['id']}.{rate['metric']}"
        elif kind == "DATA_ELEMENT_OPERAND":
            part = item["dataElementOperand"]
            combo = part.get("categoryOptionCombo", {}).get("id")
            element = part["dataElement"]["id"]
            yield f"{element}.{combo}" if combo else element
        else:
            field = {
                "INDICATOR": "indicator",
                "DATA_ELEMENT": "dataElement",
                "PROGRAM_INDICATOR": "programIndicator",
            }[kind]
            yield item[field]["id"]


def with_axes(view):
    """Rewrite the stored form of a map layer as the form the maps API accepts."""
    units = [u["id"] for u in view.get("organisationUnits", [])]
    units += [f"LEVEL-{n}" for n in view.get("organisationUnitLevels", [])]
    units += [
        f"OU_GROUP-{g['id']}"
        for row in view.get("itemOrganisationUnitGroups", [])
        for g in ([row] if "id" in row else [])
    ]
    for flag, name in (
        ("userOrganisationUnit", "USER_ORGUNIT"),
        ("userOrganisationUnitChildren", "USER_ORGUNIT_CHILDREN"),
        ("userOrganisationUnitGrandChildren", "USER_ORGUNIT_GRANDCHILDREN"),
    ):
        if view.get(flag):
            units.append(name)
    periods = view.get("rawPeriods") or [p["id"] for p in view.get("periods", [])]

    def axis(name, ids):
        return [{"dimension": name, "items": [{"id": i} for i in ids]}] if ids else []

    columns = axis("dx", list(data_ids(view)))
    for row in view.get("dataElementDimensions", []):
        column = {"dimension": row["dataElement"]["id"], "items": []}
        columns.append(column | {k: row[k] for k in ("filter",) if row.get(k)})
    # The server numbers the layers itself. Sending an old id makes updates fail.
    return {k: v for k, v in view.items() if k != "id"} | {
        "columns": columns,
        "rows": axis("ou", units),
        "filters": axis("pe", periods),
    }


def save(path, item):
    """Create the object, or replace the one with the same id."""
    if call("GET", f"{path}/{item['id']}?fields=id")[0] == 200:
        send("PUT", f"{path}/{item['id']}", item)
    else:
        send("POST", path, item)


def load_metadata(folder):
    everything = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    places = {k: v for k, v in everything.items() if k in HIERARCHY}
    # Option sets come first because an attribute can use one.
    attributes = {k: everything.pop(k) for k in ("optionSets", "options", "attributes")}
    # DHIS2 42.5.2 cannot import maps as metadata. It does not connect the objects
    # that a map layer names, so each map goes through the maps API.
    maps = everything.pop("maps")
    last = {k: v for k, v in everything.items() if k in LAST}
    forms = {k: v for k, v in everything.items() if k not in HIERARCHY | SAVED | LAST}
    saved = {k: v for k, v in everything.items() if k in SAVED}
    options = "importStrategy=CREATE_AND_UPDATE&atomicMode=ALL"
    print("places", send("POST", f"metadata?{options}", places)["response"]["stats"])
    me = send("GET", "me?fields=id")["id"]
    # The fiscal year of Solmara starts on 1 July.
    year = "FINANCIAL_YEAR_JULY"
    send("POST", f"systemSettings/analyticsFinancialYearStart?value={year}")
    root = {"additions": [{"id": ROOT_ID}]}
    for field in (
        "organisationUnits",
        "dataViewOrganisationUnits",
        "teiSearchOrganisationUnits",
    ):
        send("POST", f"users/{me}/{field}", root)
    for name, part in (
        ("attributes", attributes),
        ("forms", forms),
        ("saved", saved),
        ("last", last),
    ):
        reply = send("POST", f"metadata?{options}", part)
        print(name, reply["response"]["stats"], flush=True)
        if name == "saved":
            for item in maps:
                views = [with_axes(v) for v in item["mapViews"]]
                save("maps", item | {"mapViews": views})
            print("maps", len(maps), flush=True)


def load_values(folder):
    values = json.loads((folder / "values.json").read_text())["dataValues"]
    for start in range(0, len(values), 20000):
        batch = {"dataValues": values[start : start + 20000]}
        reply = send("POST", "dataValueSets?importStrategy=CREATE_AND_UPDATE", batch)
        print("values", start, reply["response"]["importCount"])
    marks = json.loads((folder / "completions.json").read_text())
    rows = marks["completeDataSetRegistrations"]
    for start in range(0, len(rows), 5000):
        batch = {"completeDataSetRegistrations": rows[start : start + 5000]}
        reply = send("POST", "completeDataSetRegistrations", batch)
        print("reports", start, reply["response"]["importCount"])


def load_records(folder):
    options = "async=false&importStrategy=CREATE_AND_UPDATE&atomicMode=ALL"
    options += "&skipRuleEngine=true&skipSideEffects=true"
    for name, kind, size in (
        ("tracker.json", "trackedEntities", 1000),
        ("relationships.json", "relationships", 1000),
        ("cases.json", "events", 1000),
        ("stays.json", "events", 2000),
    ):
        rows = json.loads((folder / name).read_text())[kind]
        for start in range(0, len(rows), size):
            batch = {kind: rows[start : start + size]}
            reply = send("POST", f"tracker?{options}", batch)
            print(kind, start, reply["stats"], flush=True)


def run_analytics(_folder):
    # Without this setting a zero vanishes from every chart.
    send("POST", "systemSettings/keyIncludeZeroValuesInAnalytics?value=true")
    job = send("POST", "resourceTables/analytics")["response"]["id"]
    started = time.monotonic()
    while time.monotonic() - started < 3000:
        time.sleep(5)
        steps = send("GET", f"system/tasks/ANALYTICS_TABLE/{job}")
        if any(s.get("level") == "ERROR" for s in steps):
            raise SystemExit(f"Analytics failed: {steps[:3]}")
        if any(s.get("completed") for s in steps):
            print("analytics", round(time.monotonic() - started), "s", job)
            return
    raise SystemExit("Analytics did not finish in 50 minutes")


def load_dashboards(_folder):
    for path, items in (
        ("visualizations", dashboards.visualizations()),
        ("maps", dashboards.maps()),
        ("dashboards", dashboards.dashboards()),
    ):
        for item in items:
            save(path, item)
        print(path, len(items))


STEPS = {
    "metadata": load_metadata,
    "values": load_values,
    "records": load_records,
    "analytics": run_analytics,
    "dashboards": load_dashboards,
}

if __name__ == "__main__":
    if urlparse(URL).hostname not in {"127.0.0.1", "localhost"}:
        raise SystemExit("This loader only writes to a DHIS2 on this machine.")
    for step in sys.argv[2:] or STEPS:
        STEPS[step](Path(sys.argv[1]))
