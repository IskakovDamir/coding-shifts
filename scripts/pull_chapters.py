"""Pull registered deaths by ICD-10 chapter for every country of the WHO European Region (METHOD.md, Data).

Usage: uv run python scripts/pull_chapters.py [--skipped-only | --new-only] [ISO3 ...]

For each country and year from 1990 to 2025 the script asks for all causes. A year without data, or with a cause list
other than 101, 103, 104 and 10M (added by the amendment of 2026-12-21), is left out of the scan and written to data/skipped.csv with its cause list, the WHO file
that holds it and the reason. For every other year it asks for each chapter of METHOD.md, both sexes. A chapter that
the condensed list 101 cannot isolate is recorded as refused. Answers are stored under data/raw/chapters/ and listed
in data/manifest.csv; refusals are listed in data/refused.csv.

With --skipped-only the script asks the all-causes question again for every country and year and rewrites
data/skipped.csv without pulling any chapter, so the file can be rebuilt next to answers that are already stored.

With --new-only a country-year that already has a stored all-causes answer is left as it is, and chapters are pulled
only for the others. data/skipped.csv is rewritten as without the option, and data/refused.csv keeps its rows.
"""

from __future__ import annotations

import asyncio
import csv
import sys
import time
from pathlib import Path

from shifts.server import RAW, ROOT, Server, slug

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
ICD10_LISTS = {"101", "103", "104", "10M"}
YEARS = range(1990, 2026)
SKIPPED_FIELDS = ["iso3", "year", "icd_list", "source_file", "reason"]


async def skipped_row(server: Server, iso3: str, year: int) -> dict[str, str]:
    """Why a country-year is left out: asks which cause list WHO's files hold for it, if any."""
    assert server.client is not None
    result = await server.client.call_tool("list_mortality_causes", {"country": iso3, "year": year, "limit": 1})
    row = {"iso3": iso3, "year": str(year), "icd_list": "", "source_file": "", "reason": "no data returned"}
    if result.is_error:  # 0.1.4 looks in the ICD-10 part for the year first, then in the ICD-9 file for any year
        return row
    content = result.structured_content or {}
    row["icd_list"] = content["icd_list"]
    row["source_file"] = ";".join(f["file"] for f in content["source"]["files"])
    icd9 = row["source_file"].startswith("morticd09")
    row["reason"] = "ICD-9 list" if icd9 else "list in the ICD-10 files that METHOD.md does not name"
    return row


def merge_rows(path: Path, fields: list[str], countries: list[str], new: list[dict[str, str]]) -> None:
    """Replace the rows of ``countries`` in a CSV and keep the rows of every other country."""
    old = list(csv.DictReader(path.open())) if path.exists() else []
    keep = [r for r in old if r["iso3"] not in countries]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(sorted(keep + new, key=lambda r: [r[f] for f in fields]))


async def main(countries: list[str], skipped_only: bool, new_only: bool) -> None:
    assert len(COUNTRIES) == 53, len(COUNTRIES)
    started = time.monotonic()
    refused: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []
    async with Server() as server:
        assert server.client is not None
        for iso3 in countries:
            years = 0
            for year in YEARS:
                base = Path("chapters") / iso3 / str(year)
                result = await server.client.call_tool(
                    "get_deaths_by_age", {"country": iso3, "year": year, "cause": "all", "sex": "ALL"}
                )
                icd_list = None if result.is_error else (result.structured_content or {})["cause"]["icd_list"]
                if icd_list not in ICD10_LISTS:
                    skipped.append(await skipped_row(server, iso3, year))
                    continue
                years += 1
                if skipped_only or (new_only and (RAW / base / "all.json").exists()):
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
            server.flush()
            print(f"{iso3}: {years} scanned years ({time.monotonic() - started:.0f} s)", flush=True)
    merge_rows(ROOT / "data" / "skipped.csv", SKIPPED_FIELDS, countries, skipped)
    print(f"{len(skipped)} skipped country-years")
    if not skipped_only:
        replaced = [] if new_only else countries
        merge_rows(ROOT / "data" / "refused.csv", ["iso3", "year", "icd_list", "chapter", "reason"], replaced, refused)
        print(f"{len(refused)} refused chapter queries")


if __name__ == "__main__":
    options = {a for a in sys.argv[1:] if a.startswith("--")}
    if unknown := options - {"--skipped-only", "--new-only"}:
        raise SystemExit(f"unknown option {', '.join(sorted(unknown))}")
    arguments = [a.upper() for a in sys.argv[1:] if not a.startswith("--")]
    asyncio.run(main(arguments or COUNTRIES, "--skipped-only" in options, "--new-only" in options))
