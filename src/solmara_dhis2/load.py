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
    if status >= 300 or reply.get("status") in {"ERROR", "WARNING"}:
        details = problems(reply) or [json.dumps(reply)[:1500]]
        raise SystemExit(
            f"{method} {path}: {status}\n" + "\n".join(sorted(set(details))[:40])
        )
    return reply


def load_metadata(folder):
    everything = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    places = {k: v for k, v in everything.items() if k in HIERARCHY}
    rest = {k: v for k, v in everything.items() if k not in HIERARCHY}
    options = "importStrategy=CREATE_AND_UPDATE&atomicMode=ALL"
    print("places", send("POST", f"metadata?{options}", places)["response"]["stats"])
    me = send("GET", "me?fields=id")["id"]
    root = {"additions": [{"id": ROOT_ID}]}
    for field in (
        "organisationUnits",
        "dataViewOrganisationUnits",
        "teiSearchOrganisationUnits",
    ):
        send("POST", f"users/{me}/{field}", root)
    print("forms", send("POST", f"metadata?{options}", rest)["response"]["stats"])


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
        ("cases.json", "events", 1000),
    ):
        rows = json.loads((folder / name).read_text())[kind]
        for start in range(0, len(rows), size):
            batch = {kind: rows[start : start + size]}
            reply = send("POST", f"tracker?{options}", batch)
            print(kind, start, reply["stats"], flush=True)


def run_analytics(_folder):
    send("POST", "resourceTables/analytics")
    task = "system/tasks/ANALYTICS_TABLE"
    started = time.monotonic()
    while time.monotonic() - started < 3000:
        time.sleep(10)
        jobs = send("GET", task)
        newest = next(iter(jobs.values()), []) if isinstance(jobs, dict) else jobs
        done = [n for n in newest if n.get("completed")]
        if any(n.get("level") == "ERROR" for n in newest):
            raise SystemExit(f"Analytics failed: {newest[:3]}")
        if done:
            print(
                "analytics", round(time.monotonic() - started), "s", done[0]["message"]
            )
            return
    raise SystemExit("Analytics did not finish in 50 minutes")


def load_dashboards(_folder):
    for path, items in (
        ("visualizations", dashboards.visualizations()),
        ("maps", dashboards.maps()),
        ("dashboards", dashboards.dashboards()),
    ):
        for item in items:
            exists = call("GET", f"{path}/{item['id']}?fields=id")[0] == 200
            if exists:
                send("PUT", f"{path}/{item['id']}", item)
            else:
                send("POST", path, item)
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
