"""Illness, malaria tests, nets, preventive treatment, feeding and weight for height."""

from collections import Counter

import pytest

from solmara_dhis2 import assumptions, clinic, figures, package, simulate, world


@pytest.fixture(scope="module")
def totals():
    """Reported values by data element, month and facility."""
    result = Counter()
    for v in (*clinic.values(), *figures.monthly_values()):
        result[v.element, v.period, v.facility] += v.value
    return result


def country(totals, element, year="2025"):
    return sum(n for (e, m, _), n in totals.items() if e == element and m[:4] == year)


def test_every_age_split_adds_up():
    for row in assumptions.table("clinic-visits"):
        assert sum(float(row[b]) for b in clinic.AGES) == 100, row["name"]
    assert set(assumptions.by_zone()) == {f.zone for f in world.facilities().values()}


def test_every_value_fits_the_form_it_is_sent_on():
    metadata = package.build()
    forms = {
        d["id"]: {r["dataElement"]["id"] for r in d["dataSetElements"]}
        for d in metadata["dataSets"]
    }
    combo_of = {e["id"]: e["categoryCombo"]["id"] for e in metadata["dataElements"]}
    options = {
        (c["categoryCombo"]["id"], c["id"]) for c in metadata["categoryOptionCombos"]
    }
    for v in clinic.values():
        assert v.element in forms[v.dataset]
        assert (combo_of[v.element], v.combo) in options


def test_nothing_is_given_more_often_than_there_are_visits(totals):
    pairs = (
        (clinic.NET_AT_FIRST_VISIT, figures.ANTENATAL[1]),
        (clinic.PREVENTIVE[1], figures.ANTENATAL[1]),
        (clinic.PREVENTIVE[2], figures.ANTENATAL[2]),
        (clinic.SLEPT_UNDER_NET, figures.DOSES["measles-1"][0]),
        (clinic.BREASTFED, figures.DOSES["penta-3"][0]),
    )
    for part, whole in pairs:
        assert country(totals, part) > 0
        for (element, month, facility), n in totals.items():
            if element == part:
                assert n <= totals[whole, month, facility]


def test_monthly_malaria_equals_the_weekly_cases(totals):
    people = Counter()
    for case in figures.malaria_people():
        people[case.day.strftime("%Y%m"), case.facility] += 1
    assert sum(people.values()) == sum(figures.malaria_weeks().values())
    for (month, facility), n in people.items():
        if (facility, month) in figures.reports():
            assert totals[clinic.TEST_POSITIVE, month, facility] == n
            treated = (clinic.TREATED_IN_A_DAY, clinic.TREATED_LATER)
            assert sum(totals[e, month, facility] for e in treated) == n


def test_illness_follows_the_atlas_rates(totals):
    for name, condition in (("Skin infection", "skin"), ("Cough and colds", None)):
        row = next(r for r in assumptions.table("clinic-visits") if r["name"] == name)
        expected = sum(
            f.residents * clinic.yearly_rate(row, f.zone) / 1000
            for f in clinic.first_line()
        )
        assert 0.88 < country(totals, row["new"]) / expected < 1.02, condition


def test_diarrhoea_peaks_in_the_rains_and_coughs_in_the_cool_months(totals):
    def by_month(element):
        found = Counter()
        for (e, month, _), n in totals.items():
            if e == element and month[:4] == "2025":
                found[month[4:]] += n
        return found

    diarrhoea, cough = by_month("U3jd8zVFKxY"), by_month("Cm4XUw6VAxv")
    assert max(diarrhoea, key=diarrhoea.get) in {"12", "01", "02"}
    assert max(cough, key=cough.get) in {"06", "07", "08"}


def test_only_clinics_that_reported_have_figures():
    for v in clinic.values():
        assert v.value > 0
        assert (v.facility, v.period) in figures.reports()
        if v.dataset == clinic.MORBIDITY:
            assert not world.facilities()[v.facility].is_hospital


def test_the_illness_form_belongs_to_clinics_and_is_marked_complete():
    form = next(d for d in package.build()["dataSets"] if d["id"] == clinic.MORBIDITY)
    assert len(form["organisationUnits"]) == 247
    sent = sum(c["dataSet"] == clinic.MORBIDITY for c in figures.completions())
    clinics = {f.id for f in clinic.first_line()}
    assert sent == sum(facility in clinics for facility, _ in figures.reports())


def test_malaria_programmes_stay_in_their_districts():
    nets, treated = (assumptions.covered(p) for p in ("nets", "preventiveTreatment"))
    assert treated < nets
    found = {"nets": set(), "treated": set()}
    for v in clinic.values():
        district = world.facilities()[v.facility].district
        if v.element == clinic.NET_AT_FIRST_VISIT:
            found["nets"].add(district)
        elif v.element in clinic.PREVENTIVE.values():
            found["treated"].add(district)
    assert found == {"nets": nets, "treated": treated}


def test_no_preventive_dose_in_the_first_three_months():
    for w in simulate.women():
        doses = clinic.preventive_doses(w, "irrigated-farming")
        for v in w.visits:
            if v.number in doses:
                assert (v.day - w.last_period).days >= 13 * 7


def test_the_diarrhoea_rate_counts_only_young_children():
    rate = next(
        i for i in package.build()["indicators"] if i["id"] == package.DIARRHOEA_RATE
    )
    for band, combo in clinic.AGES.items():
        assert (combo in rate["numerator"]) == band.endswith("m"), band


def test_programme_charts_count_only_programme_districts():
    """A national figure would divide by women the programme does not reach."""
    metadata = package.build()
    codes = {u["id"]: u.get("code") for u in metadata["organisationUnits"]}
    charts = {v["id"]: v for v in metadata["visualizations"]}
    for key, programme in (
        ("PaszHM9rIGA", "preventiveTreatment"),
        ("EmzsInikj26", "nets"),
        ("Vduboi9Xs5D", "nets"),
    ):
        chart = charts[key]
        assert chart["name"].endswith("(programme districts)")
        places = {codes[u["id"]] for u in chart["organisationUnits"]}
        assert places == assumptions.covered(programme)
        assert not chart["userOrganisationUnit"]
        assert "ou" in chart["filterDimensions"]
    # A table that also shows other indicators keeps its name and its places.
    assert "programme districts" not in charts["jIISuEWxmoI"]["name"]


def test_mothers_page_shows_no_sample_text():
    """Real warnings, such as a penicillin allergy, stay."""
    metadata = package.build()
    rules = {r["id"]: r for r in metadata["programRules"]}
    actions = {a["id"]: a for a in metadata["programRuleActions"]}
    assert "atg8LQkfZpd" in rules
    for rule in rules.values():
        assert all(a["id"] in actions for a in rule["programRuleActions"])
    for action in actions.values():
        assert action["programRule"]["id"] in rules
        shown = f"{action.get('content')} {action.get('data')}"
        assert "Title text" not in shown and "Header 1" not in shown
