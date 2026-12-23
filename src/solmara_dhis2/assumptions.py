"""Planning assumptions that the atlas does not hold. Edit the tables to change them."""

import csv
from functools import cache
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2] / "assumptions"


@cache
def table(name):
    with (FOLDER / f"{name}.csv").open(encoding="utf-8", newline="") as source:
        return tuple(csv.DictReader(source))


@cache
def by_zone():
    return {r["zone"]: r for r in table("prevention")}


@cache
def covered(programme):
    """Districts where a malaria programme runs: nets or preventiveTreatment."""
    rows = table("malaria-programme")
    return frozenset(r["district"] for r in rows if r[programme] == "yes")


def percent(zone, column):
    return float(by_zone()[zone][column]) / 100
