"""Compare this repository's stored answers and tables with a complete pull in another copy (METHOD.md, 2026-12-21).

Usage: uv run python scripts/compare_pull.py PATH_TO_OTHER_COPY

The amendment of 2026-12-21 keeps the answers of the first scan, which came from an earlier version of who-europe-mcp,
and adds answers from release 0.1.4 for the new country-years. To check that the two versions agree on what the scan
uses, the complete pull (scripts/pull_chapters.py, then scripts/scan.py) is repeated with release 0.1.4 in a separate
copy of the repository. This script compares that copy with this one and writes data/pull_check.csv: the number of
stored answers, how many give the same total and the same leading codes, the SHA-256 of every released table, and the
countries whose answers carry the under-registration caveat.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

from shifts.server import ROOT

TABLES = [
    "data/derived/chapter_shares.csv",
    "data/derived/flags.csv",
    "data/derived/leading_codes.csv",
    "data/derived/caveats.csv",
    "data/skipped.csv",
    "data/refused.csv",
]
UNDER_REGISTRATION = "under-registration"


def answers(root: Path) -> dict[str, dict]:
    """The stored answers listed in the manifest of ``root``, by path."""
    with (root / "data" / "manifest.csv").open(newline="") as handle:
        paths = [r["path"] for r in csv.DictReader(handle)]
    return {path: json.loads((root / path).read_text())["result"] for path in paths}


def retrieval(root: Path) -> str:
    with (root / "data" / "manifest.csv").open(newline="") as handle:
        times = sorted(r["retrieved_at"] for r in csv.DictReader(handle))
    return f"{times[0]} to {times[-1]}"


def caveat_countries(root: Path) -> str:
    with (root / "data" / "derived" / "caveats.csv").open(newline="") as handle:
        return " ".join(sorted({r["iso3"] for r in csv.DictReader(handle) if UNDER_REGISTRATION in r["caveat"]}))


def leading(result: dict) -> list[tuple[str, int]]:
    return [(top["code"], top["deaths"]) for top in result["cause"]["top_codes"]]


def main(other: Path) -> None:
    here, there = answers(ROOT), answers(other)
    shared = sorted(set(here) & set(there))
    rows = [
        ["stored answers", len(here), len(there)],
        ["retrieval (UTC)", retrieval(ROOT), retrieval(other)],
        ["answers to the same question", len(shared), len(shared)],
        ["of them with the same total", sum(here[p]["total"] == there[p]["total"] for p in shared), len(shared)],
        ["of them with the same leading codes", sum(leading(here[p]) == leading(there[p]) for p in shared), len(shared)],
        ["of them with the same cause list", sum(
            here[p]["cause"]["icd_list"] == there[p]["cause"]["icd_list"] for p in shared), len(shared)],
        *[
            [f"SHA-256 of {name}", hashlib.sha256((ROOT / name).read_bytes()).hexdigest(),
             hashlib.sha256((other / name).read_bytes()).hexdigest()]
            for name in TABLES
        ],
        ["countries with the under-registration caveat", caveat_countries(ROOT), caveat_countries(other)],
    ]  # fmt: skip
    with (ROOT / "data" / "pull_check.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["item", "this_repository", "complete_pull", "same"])
        writer.writerows([*row, "yes" if row[1] == row[2] else "no"] for row in rows)
    for row in rows:
        print(*row, sep=" | ")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).resolve())
