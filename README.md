# Solmara for DHIS2

Solmara is an invented island country. This project turns its [atlas](https://github.com/dpgcollaborative/solmara-atlas) into a working DHIS2 demo: places, forms, almost three years of figures, care records and dashboards. No figure or patient here is real.

## Start it

You need Docker, [uv](https://docs.astral.sh/uv/), about 6 GB of free memory and a clone of the atlas beside this folder. `pyproject.toml` names the atlas commits to read.

```sh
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
| Six forms, three programmes and their indicators | Definitions reused from the public Sierra Leone demo, without its people, places, sharing rules or data |
| Monthly figures from January 2024 to November 2026 for all facilities | Counted from simulated women and children |
| Care records for the Marindi district and Pyr | The same women and children |
| Dashboards | Written for the [stories](STORIES.md) |

**Figures and records agree.** `simulate.py` creates each pregnancy and child once. The monthly figures count them, and the records show them. When a facility sent no report, the records exist and the figure is missing, as in real life.

## What was changed in the reused definitions

- The postnatal stage of the Child Programme can repeat and accepts a BCG dose, because one child has several vaccination visits.
- The Child Programme has a birth registration number, copied in once the civil registry has issued it.
- Monthly reports are due after 10 days, so late and missing reports can be told apart.
- Vaccine stock is no longer split by donor project.
- Record numbers come from the generator.
- One rule on phone numbers is gone, since it only accepted numbers with 555.

## Check it

```sh
uv run pytest
uv run ruff check
```

Each story pattern has a test. For example, one test confirms that Talmera passes the malaria alert level in four weeks, and that no other commune does so at any time.
