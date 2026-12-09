"""Fetch the WHO titles of the ICD-10 categories that lead a flagged chapter-year (REPORT.md, table of flags).

Usage: uv run python scripts/icd_titles.py

Reads data/derived/leading_codes.csv, takes the three-character category of every rank 1 code reported under lists
103 and 104, and asks WHO's ICD-10 browser (version 2019) for the title of each. Writes data/icd10_titles.csv with the
address each title was read from and the retrieval time. The stored answers hold codes without titles, so this is the
one table of the repository that does not come from who-europe-mcp.
"""

from __future__ import annotations

import csv
import html
import re
import time
import urllib.request

from shifts.server import ROOT, utc_now

BROWSER = "https://icd.who.int/browse10/2019/en/GetConcept?ConceptId="


def title(category: str) -> str:
    request = urllib.request.Request(BROWSER + category, headers={"User-Agent": "python-urllib (research script)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        page = response.read().decode("utf-8")
    pattern = rf'id="{category}" class="code">{category}</a>\s*<span class="label">(.*?)</span>'
    match = re.search(pattern, page, re.DOTALL)
    if not match:
        raise SystemExit(f"no title for {category} at {BROWSER}{category}")
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", match.group(1))).split())


def main() -> None:
    with (ROOT / "data" / "derived" / "leading_codes.csv").open(newline="") as handle:
        leading = [r for r in csv.DictReader(handle) if r["rank"] == "1" and r["icd_list"] in ("103", "104")]
    rows = []
    for category in sorted({r["code"][:3] for r in leading}):
        rows.append([category, title(category), BROWSER + category, utc_now()])
        time.sleep(0.5)
    with (ROOT / "data" / "icd10_titles.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["category", "title", "source_url", "retrieved_at"])
        writer.writerows(rows)
    print(f"{len(rows)} titles")


if __name__ == "__main__":
    main()
