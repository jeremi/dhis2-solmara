# Solmara for DHIS2

Solmara is an invented island country. This project turns its [atlas](https://github.com/dpgcollaborative/solmara-atlas) into a working DHIS2 demo: places, forms, almost three years of figures, care records and dashboards. No figure or patient here is real.

## Start it

You need Docker, [uv](https://docs.astral.sh/uv/), about 7 GB of free memory and a clone of the atlas beside this folder, under the name used below. `pyproject.toml` names that folder and the atlas commits to read.

```sh
git clone https://github.com/jeremi/dhis2-solmara.git
git clone https://github.com/dpgcollaborative/solmara-atlas.git solmara-atlas-health
cd dhis2-solmara
mkdir -p build
uv run python -m solmara_dhis2.package build/metadata.json
uv run python -m solmara_dhis2.figures build
uv run python -m solmara_dhis2.records build
docker compose -f deploy/compose.yml up -d
uv run python -m solmara_dhis2.load build
```

Wait for DHIS2 to answer at `http://127.0.0.1:8085` before the last command. Sign in as `admin` with the password `district`, the default of every new DHIS2. Keep this server on your own machine.

## What is in it

| Part | Where it comes from |
| --- | --- |
| 1 country, 12 districts, 66 communes, 261 facilities | The atlas |
| 26 forms, 14 programmes, 77 indicators, 20 dashboards and their charts and maps | The public Sierra Leone demo, without its people, places, sharing rules or data |
| Monthly figures from January 2024 to November 2026 for all facilities | Counted from simulated women and children |
| Care records for the Marindi district and Pyr | The same women and children |
| Malaria cases on the map since January 2025 | The weekly reports, one point for each case |
| Hospital stays since January 2025, without names | Every simulated birth in a facility, the malaria cases, and [admission rates](assumptions/admissions.csv) |
| Beds, power, water and internet of all facilities | The atlas |
| Eight more dashboards | Written for the eight [stories](STORIES.md) |

**The demo follows the atlas.** `tests/test_atlas_agreement.py` checks that midwives can attend the births, that hospitals have beds for their patients, that child deaths fit the national figures, and that Elvessa's family is the same.

**Figures and records agree.** `simulate.py` creates each pregnancy and child once. The monthly figures count them, and the records show them. When a facility sent no report, the records exist and the figure is missing, as in real life.

## Health assumptions

The atlas holds the first assumptions, such as coverage and the yearly cases of each condition. The tables in [`assumptions`](assumptions) add the rest. Change a number there, build again, and the demo follows.

| Table | What it sets |
| --- | --- |
| [Clinic visits](assumptions/clinic-visits.csv) | Illness by age, return visits and referrals |
| [Admissions](assumptions/admissions.csv) | Hospital stays by diagnosis, age, length and outcome |
| [Prevention](assumptions/prevention.csv) | Nets, preventive malaria treatment, breastfeeding and wasting by zone |
| [Malaria programme](assumptions/malaria-programme.csv) | Districts that give nets and preventive treatment |

Malaria is low in Solmara. WHO recommends preventive treatment in pregnancy for areas of moderate to high transmission in Africa. In this story, Solmara once gave it more widely and is withdrawing with care, so five districts still give it, never before the thirteenth week. Ten districts give nets. Elsewhere those maps show no data, not zero.

Brenholm and Ketterin have no hospital. Their stays are all births, and other patients are counted where they are treated.

**These are invented planning figures.** An AI reviewer checked them for plausibility on 23 December 2026. No health specialist has reviewed them yet.

## Places

`mapping/places.csv` lists each of the 1,332 Sierra Leone places with the Solmara place that takes its role: a district for a district, a hospital for a hospital. Several old places can share a new one. Every saved chart, map and report uses the new places, and a test finds no old name, id or coordinate.

## What has data

On 23 December 2026 all 20 reused dashboards opened with data in every chart and map. The forms and programmes that no dashboard uses, such as tuberculosis and HIV care, have no records.

Figures end in November 2026. Charts and maps that followed today's date in the original now have fixed periods, so they do not go empty later. Charts for the whole of 2026 look like a decline. Births and BCG doses are counted where they happen, so a district with a hospital can pass 100%.

## What was left out

- Users, groups, roles, and the messages, mailings and lists that need them.
- Outside background maps and the two maps of night-time light. Solmara is not on them.
- Uploaded files and links, and the *Info Videos* and *Top Contacts* dashboards.
- One stage that belongs to no programme, with its rule, and four rule actions on fields that no form has.

`src/solmara_dhis2/reuse.py` gives the reason for each.

## What was changed in the reused definitions

- The postnatal stage of the Child Programme can repeat and accepts a BCG dose, because one child has several vaccination visits.
- The Child Programme has a birth registration number, copied in once the civil registry has issued it.
- Monthly reports are due after 10 days, so late and missing reports can be told apart.
- Vaccine stock is no longer split by donor project.
- Record numbers come from the generator.
- A child's page shows the weight gained since birth. The average weight it showed before was wrong for a child with several visits.
- The diarrhoea rate under five counts all new cases in children under five. The reused formula left most of them out and counted adults.
- A rule that printed sample text on every mother's page is removed.
- The fiscal year starts in July, as in Solmara.
- The shares of facilities with power, water and internet divide by the facilities of the place shown. The original count failed for a commune without a facility.
- Four indicators on height and body mass now match their names. One for boys of ten counted boys of five.
- Charts of bed nets and preventive malaria treatment say "programme districts", because the programmes do not run everywhere.
- The Child Programme has a list of children who missed a visit, and its visits show weight and doses.
- Zeros are stored for vaccine stock, measles doses and malaria, and shown in charts, so an empty fridge does not look like a missing report.
- One rule on phone numbers is gone, since it only accepted numbers with 555.

## Check it

`browser/shots.py` and `browser/records.py` open every story and save screenshots. `browser/reused.py` opens the 20 reused dashboards and lists charts without data. `browser/correction.py` corrects the Odrena report and puts the mistake back.

```sh
uv run pytest
uv run ruff check
```

Each story pattern has a test. For example, one test confirms that Talmera passes the malaria alert level in four weeks, and that no other commune does so at any time.

## Licence

The code is under [Apache 2.0](LICENSE). The reused DHIS2 definitions keep their own terms. [Licences and sources](NOTICE.md)
