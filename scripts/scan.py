"""Run the scan of METHOD.md on the stored answers.

Usage: uv run python scripts/scan.py

Checks the validation case first (Kazakhstan, G00-G99, flagged between 2010 and 2016) and stops if it fails, as
METHOD.md requires. Then writes data/derived/chapter_shares.csv (every country, ICD-10 year and chapter) and
data/derived/flags.csv (every step and drift with its shares, counts and labels).
"""

from __future__ import annotations

import csv
from collections import Counter

from shifts.scan import flags, load
from shifts.server import ROOT

OUT = ROOT / "data" / "derived"


def main() -> None:
    series = load()
    found = flags(series)
    validation = [
        f for f in found if f["iso3"] == "KAZ" and f["chapter"] == "G00-G99" and 2010 <= f["from_year"]
        and f["to_year"] <= 2016
    ]  # fmt: skip
    if not validation:
        raise SystemExit("validation failed: Kazakhstan's G00-G99 is not flagged between 2010 and 2016")
    print("validation passed:", [(f["kind"], f["from_year"], f["to_year"], f["change_points"]) for f in validation])

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "chapter_shares.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["iso3", "year", "icd_list", "chapter", "deaths", "all_deaths", "share"])
        for (iso3, chapter), points in sorted(series.items()):
            for year, p in sorted(points.items()):
                writer.writerow([iso3, year, p.icd_list, chapter, int(p.deaths), int(p.total), f"{p.share:.5f}"])
    with (OUT / "flags.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(found[0]))
        writer.writeheader()
        writer.writerows(found)

    countries = {iso3 for iso3, _ in series}
    years = sum(len({y for (c, _), pts in series.items() if c == iso3 for y in pts}) for iso3 in countries)
    unexplained = [f for f in found if not f["labels"]]
    print(f"{len(countries)} countries, {years} country-years, {len(found)} flags, {len(unexplained)} without a label")
    print("flags by chapter:", Counter(f["chapter"] for f in found).most_common())
    print("countries with unlabelled flags:", Counter(f["iso3"] for f in unexplained).most_common())


if __name__ == "__main__":
    main()
