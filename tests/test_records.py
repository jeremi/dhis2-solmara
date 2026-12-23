from collections import Counter

import pytest

from solmara_dhis2 import figures, package, records, reuse, simulate, world
from solmara_dhis2.hierarchy import facility_id


@pytest.fixture(scope="module")
def entities():
    return records.entities()


def attributes(entity):
    return {
        a["attribute"]: a["value"]
        for e in entity["enrollments"]
        for a in e["attributes"]
    }


def by_name(entities, given, family):
    return [
        e
        for e in entities
        if (attributes(e)["w75KJ2mc4zz"], attributes(e)["zDhUuAYrxNC"])
        == (given, family)
    ]


def values(event):
    return {v["dataElement"]: v["value"] for v in event["dataValues"]}


def test_records_agree_with_the_monthly_reports(entities):
    """In Marindi each record of care is one count in the monthly report."""
    marindi = {k for k, f in world.facilities().items() if f.district == "XS-0202"}
    ids = {facility_id(k): k for k in marindi}
    seen = Counter()
    for entity in entities:
        for enrollment in entity["enrollments"]:
            for event in enrollment["events"]:
                facility = ids.get(event["orgUnit"])
                planned = event["status"] == "SCHEDULE"
                if facility is None or planned or records.CARD_NOTE in str(event):
                    continue
                month = event["occurredAt"][:7].replace("-", "")
                got = values(event)
                if event["programStage"] == records.FIRST_VISIT:
                    seen["fbfJHSPpUQD", month, facility] += 1
                if got.get(records.PENTA_DOSE) == "3":
                    seen["n6aMJNLdvep", month, facility] += 1
                if got.get(records.MEASLES_DOSE) == "true":
                    seen["YtbsuPPo010", month, facility] += 1
                if event["programStage"] == records.CARE_AT_BIRTH:
                    seen["gQNFkFkObU8", month, facility] += 1
    reported = Counter()
    for v in figures.monthly_values():
        if v.facility in marindi:
            reported[v.element, v.period, v.facility] += v.value
    # Home births are reported by the clinic and have no care-at-birth record.
    for v in figures.monthly_values():
        home = v.element == figures.LIVE_BIRTHS and v.combo == figures.AT_HOME
        if home and v.facility in marindi:
            reported[v.element, v.period, v.facility] -= v.value
    facility, month, true, _ = simulate.TYPING_ERROR
    reported["fbfJHSPpUQD", month, facility] = true
    kinds = {"fbfJHSPpUQD", "n6aMJNLdvep", "YtbsuPPo010", "gQNFkFkObU8"}
    checked = 0
    for element, month, facility in set(seen) | set(reported):
        if element in kinds and (facility, month) in figures.reports():
            key = element, month, facility
            assert seen[key] == reported[key], key
            checked += 1
    assert checked > 2000


def test_elvessa_and_nela(entities):
    (elvessa,) = by_name(entities, "Elvessa", "Corgan")
    (nela,) = by_name(entities, "Nela", "Corgan")
    stages = [e["programStage"] for e in elvessa["enrollments"][0]["events"]]
    assert stages.pop(0) == records.EARLIER_BIRTH  # Lina, born in 2019.
    assert stages[0] == records.FIRST_VISIT and stages.count(records.NEXT_VISIT) == 3
    assert stages[-1] == records.CARE_AT_BIRTH
    birth, visit, second, third = nela["enrollments"][0]["events"]
    assert [values(e)[records.PENTA_DOSE] for e in (visit, second, third)] == [
        "1", "2", "3",
    ]  # fmt: skip
    assert birth["orgUnit"] == facility_id("HF-002")
    assert birth["occurredAt"] == "2026-03-12"
    assert values(birth)[records.BIRTH_WEIGHT] == "3240"
    assert visit["orgUnit"] == facility_id("HC-001")
    assert visit["occurredAt"] == "2026-04-23"
    assert attributes(nela)[package.BIRTH_REGISTRATION] == "BR-XS-0202-2026-000668"


def test_casimo_keeps_the_doses_on_the_foreign_card(entities):
    (casimo,) = by_name(entities, "Casimo", "Peravel")
    events = casimo["enrollments"][0]["events"]
    card = [e for e in events if records.CARD_NOTE in str(e)]
    given_here = [e for e in events if e not in card]
    assert [values(e).get(records.PENTA_DOSE) for e in card] == [None, "1", "2", "3"]
    assert [e["occurredAt"] for e in given_here] == ["2026-02-17", "2026-03-17"]
    assert casimo["enrollments"][0]["enrolledAt"] == "2026-02-17"


def test_the_waiting_children_of_pyr_are_overdue(entities):
    waiting = [
        e
        for entity in entities
        for n in entity["enrollments"]
        for e in n["events"]
        if e["status"] == "SCHEDULE"
    ]
    due = sum(len(c.due) for c in simulate.children())
    assert len(waiting) == due and 10 <= due <= 80
    assert all("occurredAt" not in e and not e["dataValues"] for e in waiting)
    assert all("2026-01-10" <= e["scheduledAt"] <= "2026-04-20" for e in waiting)


def test_every_case_is_in_a_built_up_area_of_its_commune():
    for case in records.malaria_cases():
        x, y = case["geometry"]["coordinates"]
        areas = records.homes(records.by_id()[case["orgUnit"]].commune)
        assert any(records.inside(x, y, ring) for ring in areas), case["event"]


def test_no_sensitive_result_is_recorded(entities):
    names = {i["id"]: i["name"] for i in package.reused()["dataElements"]}
    used = {
        v["dataElement"]
        for e in entities
        for n in e["enrollments"]
        for ev in n["events"]
        for v in ev["dataValues"]
    }
    for key in used:
        for word in ("HIV", "ARV", "RPR", "CD4", "syphil"):
            assert word not in names[key]


def test_ids_are_unique(entities):
    ids = [e["trackedEntity"] for e in entities]
    ids += [n["enrollment"] for e in entities for n in e["enrollments"]]
    ids += [v["event"] for e in entities for n in e["enrollments"] for v in n["events"]]
    ids += [c["event"] for c in records.malaria_cases()]
    assert len(ids) == len(set(ids))


def test_malaria_cases_equal_the_weekly_report():
    cases = Counter(c["orgUnit"] for c in records.malaria_cases())
    weekly = Counter()
    for (facility, week), n in figures.malaria_weeks().items():
        if week.startswith(("2025", "2026")):
            weekly[facility_id(facility)] += n
    assert cases == +weekly


def test_the_birth_notification_holds_only_agreed_fields():
    note = records.birth_notification()
    assert set(note) == {
        "transactionId", "child", "mother", "father", "comment",
    }  # fmt: skip
    assert note["child"]["weightAtBirthKg"] == 3.24
    text = str(note).lower()
    for word in ("blood", "haemoglobin", "hiv", "apgar", "antenatal", "bcg"):
        assert word not in text


def test_the_package_assigns_every_facility():
    metadata = package.build()
    for kind in ("dataSets", "programs"):
        for item in metadata[kind]:
            if item["id"] in reuse.NATIONAL:
                assert len(item["organisationUnits"]) == 261
    keys = [i["id"] for items in metadata.values() for i in items]
    assert len(keys) == len(set(keys))


def test_the_waiting_list_asks_for_overdue_visits_of_children():
    metadata = package.build()
    (waiting,) = metadata["programStageWorkingLists"]
    stage = next(
        s for s in metadata["programStages"] if s["id"] == waiting["programStage"]["id"]
    )
    assert stage["program"]["id"] == waiting["program"]["id"] == records.CHILDREN
    assert waiting["programStageQueryCriteria"]["eventStatus"] == "OVERDUE"
    shown = {
        r["dataElement"]["id"]
        for r in stage["programStageDataElements"]
        if r["displayInReports"]
    }
    assert {records.PENTA_DOSE, package.BCG_DOSE} <= shown


def test_the_child_page_shows_weight_gained_and_no_average():
    """With several visits DHIS2 works out the average weight wrongly."""
    shown = {
        i["name"]
        for i in package.build()["programIndicators"]
        if i["program"]["id"] == records.CHILDREN and i.get("displayInForm")
    }
    assert "Average weight (g)" not in shown
    assert "Weight gained since birth (g)" in shown
