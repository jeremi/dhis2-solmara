"""Read Solmara atlas files from a pinned commit, whatever is checked out."""

import csv
import io
import json
import subprocess
import tomllib
from functools import cache
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]


@cache
def settings():
    with (PROJECT / "pyproject.toml").open("rb") as source:
        return tomllib.load(source)["tool"]["solmara"]


@cache
def text(path, commit="health-commit"):
    config = settings()
    return subprocess.run(
        ["git", "-C", PROJECT / config["atlas"], "show", f"{config[commit]}:{path}"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout


def table(path, commit="health-commit"):
    return list(csv.DictReader(io.StringIO(text(path, commit)), strict=True))


def geojson(path):
    return json.loads(text(path))["features"]
