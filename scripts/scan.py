"""Run the scan of METHOD.md on the stored answers.

Usage: uv run python scripts/scan.py

Checks the validation case first (Kazakhstan, G00-G99, flagged between 2010 and 2016) and stops if it fails, as
METHOD.md requires. Then writes data/derived/chapter_shares.csv (every country, ICD-10 year and chapter) and
data/derived/flags.csv (every step and drift with its shares, counts and labels).

Added on 2026-12-09 (METHOD.md, amendment): data/derived/leading_codes.csv, the leading codes that the stored answers
hold for the chapter in the two years of every flag, and data/derived/caveats.csv, the caveats that the stored
all-causes answers carry for each country. Both only copy what the answers hold, so that scripts/report.py can run
without the answers themselves.
"""

from __future__ import annotations

import csv
import json
from collections import Counter

from shifts.names import COUNTRY_NAMES
from shifts.scan import flags, load
from shifts.server import RAW, ROOT, slug

OUT = ROOT / "data" / "derived"


def leading_codes(found: list[dict[str, object]]) -> list[list[object]]:
    """The codes with the most deaths (at most 20, as stored) in the chapter, for both years of every flag."""
    rows = []
    for iso3, chapter, year in sorted(
        {(f["iso3"], f["chapter"], f[k]) for f in found for k in ("from_year", "to_year")}
    ):
        cause = json.loads((RAW / "chapters" / iso3 / str(year) / f"{slug(chapter)}.json").read_text())["result"][
            "cause"
        ]
        for rank, top in enumerate(cause["top_codes"], start=1):
            rows.append([iso3, chapter, year, cause["icd_list"], rank, top["code"], top["deaths"]])
    return rows


def caveats() -> list[list[str]]:
    """Every caveat in the source block of the stored all-causes answers, once per country."""
    found = set()
    for path in sorted((RAW / "chapters").glob("*/*/all.json")):
        result = json.loads(path.read_text())["result"]
        iso3 = result["country"]["iso3"]
        assert result["country"]["name"] == COUNTRY_NAMES[iso3], (iso3, result["country"]["name"])
        found.update((iso3, text) for text in result["source"]["caveats"])
    return [list(row) for row in sorted(found)]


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
    with (OUT / "leading_codes.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["iso3", "chapter", "year", "icd_list", "rank", "code", "deaths"])
        writer.writerows(leading_codes(found))
    with (OUT / "caveats.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["iso3", "caveat"])
        writer.writerows(caveats())

    countries = {iso3 for iso3, _ in series}
    years = sum(len({y for (c, _), pts in series.items() if c == iso3 for y in pts}) for iso3 in countries)
    unexplained = [f for f in found if not f["labels"]]
    print(f"{len(countries)} countries, {years} country-years, {len(found)} flags, {len(unexplained)} without a label")
    print("flags by chapter:", Counter(f["chapter"] for f in found).most_common())
    print("countries with unlabelled flags:", Counter(f["iso3"] for f in unexplained).most_common())


if __name__ == "__main__":
    main()
