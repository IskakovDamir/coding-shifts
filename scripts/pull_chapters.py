"""Pull registered deaths by ICD-10 chapter for every country of the WHO European Region (METHOD.md, Data).

Usage: uv run python scripts/pull_chapters.py [ISO3 ...]

For each country and year from 1990 to 2025 the script asks for all causes; a year without data, or with an ICD-9
cause list, is skipped. For every ICD-10 year it asks for each chapter of METHOD.md, both sexes. A chapter that the
condensed list 101 cannot isolate is recorded as refused. Answers are stored under data/raw/chapters/ and listed in
data/manifest.csv; refusals are listed in data/refused.csv.
"""

from __future__ import annotations

import asyncio
import csv
import sys
import time
from pathlib import Path

from shifts.server import ROOT, Server, slug

COUNTRIES = [
    "ALB",
    "AND",
    "ARM",
    "AUT",
    "AZE",
    "BLR",
    "BEL",
    "BIH",
    "BGR",
    "HRV",
    "CYP",
    "CZE",
    "DNK",
    "EST",
    "FIN",
    "FRA",
    "GEO",
    "DEU",
    "GRC",
    "HUN",
    "ISL",
    "IRL",
    "ISR",
    "ITA",
    "KAZ",
    "KGZ",
    "LVA",
    "LTU",
    "LUX",
    "MLT",
    "MCO",
    "MNE",
    "NLD",
    "MKD",
    "NOR",
    "POL",
    "PRT",
    "MDA",
    "ROU",
    "RUS",
    "SMR",
    "SRB",
    "SVK",
    "SVN",
    "ESP",
    "SWE",
    "CHE",
    "TJK",
    "TUR",
    "TKM",
    "UKR",
    "GBR",
    "UZB",
]
CHAPTERS = [
    "A00-B99", "C00-D48", "D50-D89", "E00-E90", "F00-F99", "G00-G99", "H00-H59", "H60-H95", "I00-I99", "J00-J99",
    "K00-K93", "L00-L99", "M00-M99", "N00-N99", "O00-O99", "P00-P96", "Q00-Q99", "R00-R99", "V01-Y98", "U00-U99",
]  # fmt: skip
ICD10_LISTS = {"101", "103", "104"}
YEARS = range(1990, 2026)


async def main(countries: list[str]) -> None:
    assert len(COUNTRIES) == 53, len(COUNTRIES)
    started = time.monotonic()
    refused: list[dict[str, str]] = []
    async with Server() as server:
        assert server.client is not None
        for iso3 in countries:
            years = 0
            for year in YEARS:
                base = Path("chapters") / iso3 / str(year)
                result = await server.client.call_tool(
                    "get_deaths_by_age", {"country": iso3, "year": year, "cause": "all", "sex": "ALL"}
                )
                if result.is_error:
                    continue
                icd_list = (result.structured_content or {}).get("cause", {}).get("icd_list")
                if icd_list not in ICD10_LISTS:
                    continue
                await server.call(
                    "get_deaths_by_age",
                    {"country": iso3, "year": year, "cause": "all", "sex": "ALL"},
                    base / "all.json",
                )
                for chapter in CHAPTERS:
                    args = {"country": iso3, "year": year, "cause": chapter, "sex": "ALL"}
                    try:
                        await server.call("get_deaths_by_age", args, base / f"{slug(chapter)}.json")
                    except RuntimeError as error:
                        refused.append({"iso3": iso3, "year": str(year), "icd_list": icd_list, "chapter": chapter,
                                        "reason": str(error)[:300]})  # fmt: skip
                years += 1
            server.flush()
            print(f"{iso3}: {years} ICD-10 years ({time.monotonic() - started:.0f} s)", flush=True)
    path = ROOT / "data" / "refused.csv"
    old = list(csv.DictReader(path.open())) if path.exists() else []
    keep = [r for r in old if r["iso3"] not in countries]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["iso3", "year", "icd_list", "chapter", "reason"])
        writer.writeheader()
        writer.writerows(sorted(keep + refused, key=lambda r: (r["iso3"], r["year"], r["chapter"])))
    print(f"{len(refused)} refused chapter queries")


if __name__ == "__main__":
    asyncio.run(main([c.upper() for c in sys.argv[1:]] or COUNTRIES))
