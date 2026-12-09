"""Write REPORT.md and the generated parts of README.md from the released tables (METHOD.md, Output).

Usage: uv run python scripts/report.py [--check]

Every number in REPORT.md, and every number between the `generated` markers of README.md, is computed here from the
tables under data/, so the texts cannot drift from the data. With --check the script renders both again and fails if
a file differs, or if a number that the amendment of METHOD.md quotes is no longer the computed one.

The fixed part of the method (the rules, the thresholds and the two labels) is imported from shifts.scan and is not
changed here. What this script adds is presentation of the same flags and the measurements that the amendment of
2026-12-09 lists as added after the report.
"""

from __future__ import annotations

import csv
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date
from email.utils import parsedate_to_datetime
from itertools import pairwise

from shifts.names import CHAPTER_NAMES, COUNTRY_NAMES
from shifts.scan import DRIFT_MIN, SE_MULTIPLE, STEP_MIN, Point, _noise, is_drift, is_step
from shifts.server import ROOT

DATA = ROOT / "data"
WMD_PAGE = "https://www.who.int/data/data-collection-tools/who-mortality-database"
ONS_URL = (
    "https://www.ons.gov.uk/peoplepopulationandcommunity/healthandsocialcare/causesofdeath/articles/"
    "leadingcausesofdeathuk/2001to2018"
)
FORMAT_LABEL = "cause list changed"
COVID_LABEL = "COVID-19"
KNOWN_CASE = ("KAZ", "G00-G99", 2010, 2016)  # the validation window of METHOD.md
EARLIER_ANALYSIS = ["KAZ", "KGZ", "TJK", "TKM", "UZB"]  # the countries of IskakovDamir/central-asia-yll


def read(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


FLAGS = [
    dict(f, y0=int(f["from_year"]), y1=int(f["to_year"]), change=float(f["change_points"]))
    for f in read("derived/flags.csv")
]
POINTS: dict[tuple[str, str], dict[int, Point]] = {}
for _r in read("derived/chapter_shares.csv"):
    POINTS.setdefault((_r["iso3"], _r["chapter"]), {})[int(_r["year"])] = Point(
        _r["iso3"], int(_r["year"]), _r["icd_list"], _r["chapter"], int(_r["deaths"]), int(_r["all_deaths"])
    )
LEADING: dict[tuple[str, str, int], list[dict[str, str]]] = {}
for _r in read("derived/leading_codes.csv"):
    LEADING.setdefault((_r["iso3"], _r["chapter"], int(_r["year"])), []).append(_r)
TITLES = {r["category"]: r["title"] for r in read("icd10_titles.csv")}
SKIPPED = read("skipped.csv")
CAVEATS = read("derived/caveats.csv")
MANIFEST = read("manifest.csv")

COVID = [f for f in FLAGS if COVID_LABEL in f["labels"]]
OTHERS = [f for f in FLAGS if COVID_LABEL not in f["labels"]]
UNLABELLED = [f for f in OTHERS if not f["labels"]]
FORMAT = [f for f in OTHERS if FORMAT_LABEL in f["labels"]]
TOTALS = {(iso3, year): p.total for (iso3, _), series in POINTS.items() for year, p in series.items()}
COUNTRY_YEARS = defaultdict(list)
for _iso3, _year in sorted(TOTALS):
    COUNTRY_YEARS[_iso3].append(_year)


def pct(share: float, digits: int = 1) -> str:
    return f"{share * 100:.{digits}f}%"


def listing(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def spans(years: list[int]) -> str:
    """Years as ranges: [1996, 1997, 1999] gives "1996-1997 and 1999"."""
    runs = [[years[0]]]
    for year in years[1:]:
        if year == runs[-1][-1] + 1:
            runs[-1].append(year)
        else:
            runs.append([year])
    return listing([str(r[0]) if len(r) == 1 else f"{r[0]}-{r[-1]}" for r in runs])


def dotted(code: str) -> str:
    return code if len(code) == 3 else f"{code[:3]}.{code[3:]}"


def chapter(code: str) -> str:
    return f"{code} ({CHAPTER_NAMES[code]})"


def format_change(f: dict) -> str:
    return f"{f['from_list']} to {f['to_list']}" if f["from_list"] != f["to_list"] else ""


def shares(f: dict, digits: int = 1) -> str:
    return f"{pct(float(f['from_share']), digits)} to {pct(float(f['to_share']), digits)}"


def passes_noise(a: Point, b: Point) -> bool:
    return abs(b.share - a.share) > SE_MULTIPLE * _noise(a, b)


def episodes(flags: list[dict]) -> list[list[dict]]:
    """Flags of one country and chapter whose year spans overlap or share a year are one episode."""
    out: list[list[dict]] = []
    for f in sorted(flags, key=lambda f: (f["iso3"], f["chapter"], f["y0"], f["y1"])):
        last = out[-1] if out else None
        same_series = last and (last[0]["iso3"], last[0]["chapter"]) == (f["iso3"], f["chapter"])
        if same_series and f["y0"] <= max(g["y1"] for g in last):
            last.append(f)
        else:
            out.append([f])
    return out


def leading_cell(iso3: str, code: str, year: int) -> str:
    """The code with the most deaths in the chapter that year, its share of the chapter, and its category title."""
    rows = LEADING.get((iso3, code, year))
    if not rows:
        return "no deaths in the chapter"
    if rows[0]["icd_list"] == "101":
        return "list 101: the chapter is one category"
    top = rows[0]["code"]
    share = int(rows[0]["deaths"]) / POINTS[(iso3, code)][year].deaths
    return f"{dotted(top)}, {share:.0%} ({TITLES[top[:3]]})"


def opposite_move(f: dict) -> str:
    """The other chapter whose share moved most against the flagged change between the same two years."""
    moves = []
    for code in CHAPTER_NAMES:
        series = POINTS[(f["iso3"], code)]
        if code != f["chapter"] and f["y0"] in series and f["y1"] in series:
            moves.append(((series[f["y1"]].share - series[f["y0"]].share) * 100, code))
    move, code = min(moves) if f["change"] > 0 else max(moves)
    return f"{code} {move:+.1f}" if move * f["change"] < 0 else ""


def last_year_cell(f: dict) -> str:
    """Whether at least half of the flagged change is still there in the last year the country reports."""
    series = POINTS[(f["iso3"], f["chapter"])]
    last = max(series)
    if last == f["y1"]:
        return "end year is the last"
    kept = (series[last].share - series[f["y0"]].share) / (series[f["y1"]].share - series[f["y0"]].share)
    return f"{last}: {pct(series[last].share)}, {'persists' if kept >= 0.5 else 'does not persist'}"


def all_cause_change(f: dict) -> float:
    return int(f["to_total"]) / int(f["from_total"]) - 1


def large_changes(code: str, kind: str = "step") -> tuple[int, int]:
    """Changes in one chapter that meet the size and noise conditions of a step or a drift: (flagged, all)."""
    gap, size = (1, STEP_MIN) if kind == "step" else (5, DRIFT_MIN)
    flagged = {(f["iso3"], f["y1"]) for f in FLAGS if f["chapter"] == code and f["kind"] == kind}
    found = [
        (iso3, year)
        for (iso3, c), series in POINTS.items()
        if c == code
        for year, b in series.items()
        if year - gap in series
        and abs(b.share - series[year - gap].share) >= size
        and passes_noise(series[year - gap], b)
    ]
    return sum(pair in flagged for pair in found), len(found)


def mirror_falls() -> int:
    """Year-on-year falls that stay unflagged although the same two shares in the opposite order would be a step."""
    return sum(
        year - 1 in series and b.share < series[year - 1].share and is_step(b, series[year - 1])
        and not is_step(series[year - 1], b)
        for series in POINTS.values()
        for year, b in series.items()
    )  # fmt: skip


def gap_steps() -> list[tuple[Point, Point]]:
    """Neighbouring reported years more than one year apart whose change meets all three step conditions."""
    return [
        (series[y0], series[y1])
        for _, series in sorted(POINTS.items())
        for y0, y1 in pairwise(sorted(series))
        if y1 - y0 > 1 and is_step(series[y0], series[y1])
    ]


def mortality_events() -> str:
    """The unlabelled step rises in the external causes chapter, each with its leading code in the end year."""
    parts = []
    for f in sorted(UNLABELLED, key=lambda f: COUNTRY_NAMES[f["iso3"]]):
        if f["chapter"] == "V01-Y98" and f["kind"] == "step" and f["change"] > 0:
            top = LEADING[(f["iso3"], f["chapter"], f["y1"])][0]
            parts.append(
                f"{int(top['deaths']):,} of {int(f['to_deaths']):,} deaths in {COUNTRY_NAMES[f['iso3']]} in {f['y1']} "
                f'(code {dotted(top["code"])}, in the category "{TITLES[top["code"][:3]]}")'
            )
    return (
        "Some flags are mortality events: in the external causes chapter (V01-Y98) the leading code of the end year "
        f"holds {listing(parts)}."
    )


def coverage() -> str:
    scanned = len(TOTALS)
    reasons = Counter(r["reason"] for r in SKIPPED)
    years = sorted({int(r["year"]) for r in SKIPPED} | {y for _, y in TOTALS})
    other = defaultdict(lambda: defaultdict(list))
    for r in SKIPPED:
        if r["reason"].startswith("list"):
            other[r["icd_list"]][r["iso3"]].append(int(r["year"]))
    other_text = listing(
        [
            f"list {icd_list} ("
            + ", ".join(f"{COUNTRY_NAMES[iso3]} {spans(ys)}" for iso3, ys in sorted(by_country.items()))
            + ")"
            for icd_list, by_country in sorted(other.items())
        ]
    )
    absent = []
    for iso3 in sorted({r["iso3"] for r in SKIPPED} - set(COUNTRY_YEARS)):
        by_reason = defaultdict(list)
        for r in SKIPPED:
            if r["iso3"] == iso3:
                by_reason[r["reason"]].append(int(r["year"]))
        absent.append(
            f"{COUNTRY_NAMES[iso3]} ({listing([f'{reason} in {spans(ys)}' for reason, ys in sorted(by_reason.items())])})"
        )
    return (
        f"- Coverage: the pull asked who-europe-mcp for every year from {years[0]} to {years[-1]} for the "
        f"{len({r['iso3'] for r in SKIPPED} | set(COUNTRY_YEARS))} countries of the WHO European Region "
        f"({scanned + len(SKIPPED):,} country-years). {scanned:,} country-years in {len(COUNTRY_YEARS)} countries are "
        f"reported under the cause lists 101, 103 or 104 and are scanned. Of the other {len(SKIPPED)}, "
        f"{reasons['ICD-9 list']} are reported under an ICD-9 list, {reasons['no data returned']} returned no data, and "
        f"{sum(len(ys) for c in other.values() for ys in c.values())} sit in WHO's ICD-10 files under lists that "
        f"METHOD.md does not name and are left out: {other_text}. {listing(absent)} have no scanned year. "
        "`data/skipped.csv` lists every country-year that was left out, with its reason."
    )


def data_section() -> list[str]:
    files = sorted({part for r in MANIFEST for part in r["source_files"].split(";")})
    dates = sorted({parsedate_to_datetime(part.split("@")[1]).date() for part in files})
    retrieved = sorted(r["retrieved_at"] for r in MANIFEST)
    assert len(dates) == 1 and retrieved[0][:10] == retrieved[-1][:10], (dates, retrieved[0], retrieved[-1])
    day = f"{dates[0].day} {dates[0]:%B %Y}"
    accessed = date.fromisoformat(retrieved[0][:10])
    accessed = f"{accessed.day} {accessed:%B %Y}"
    names = [part.split("@")[0] for part in files]
    return [
        "## Data",
        "",
        (
            f"- Source: the WHO Mortality Database, raw data files {names[0]} to {names[-1]}. Every stored answer "
            f"carries the date that WHO's server gave for its file, and for all {len(files)} files that date is {day}."
        ),
        (
            f"- Retrieval: {len(MANIFEST):,} answers of who-europe-mcp, retrieved on {retrieved[0][:10]} between "
            f"{retrieved[0][11:16]} and {retrieved[-1][11:16]} UTC. `data/manifest.csv` lists each answer with its "
            "retrieval time, its SHA-256 and the WHO file it was computed from."
        ),
        (
            f"- How to cite the data: World Health Organization. WHO Mortality Database, raw data files {names[0]} to "
            f"{names[-1]} (last modified {day}). Geneva: WHO. Accessed {accessed}. {WMD_PAGE}"
        ),
        (
            "- WHO's conditions for these files apply to this repository and to anyone who reuses its tables. WHO is "
            "acknowledged as the source of the data. Anyone who wants the files is referred to WHO, which keeps them up "
            "to date, and the files and the stored answers are kept out of this repository for that reason. The data "
            "are not used commercially. The analyses, interpretations and conclusions are those of the author, Damir "
            "Iskakov, and WHO is responsible only for providing the original data."
        ),
        (
            "- The released tables under `data/` hold deaths by ICD-10 chapter, the flags, the leading codes of every "
            "flagged chapter-year and the country-years left out; `data/README.md` describes every column. Country "
            "names are those of the WHO Mortality Database country table as the stored answers carry them. The titles "
            "of ICD-10 categories were read from WHO's ICD-10 browser (version 2019) and are listed with their "
            "addresses in `data/icd10_titles.csv`."
        ),
    ]


def flags_section() -> list[str]:
    exact = sum(
        sum(POINTS[(iso3, code)][year].deaths for code in CHAPTER_NAMES) == total
        for (iso3, year), total in TOTALS.items()
    )
    gap, gap_iso3, gap_year = max(
        (abs(sum(POINTS[(iso3, code)][year].deaths for code in CHAPTER_NAMES) / total - 1), iso3, year)
        for (iso3, year), total in TOTALS.items()
    )
    lengths = Counter((r["icd_list"], len(r["code"])) for rows in LEADING.values() for r in rows)
    n103, n104 = lengths[("103", 3)] + lengths[("103", 4)], lengths[("104", 3)] + lengths[("104", 4)]
    ends = [f["y1"] for f in UNLABELLED]
    either = sum(any(2020 <= y <= 2022 for y in (f["y0"], f["y1"])) for f in UNLABELLED)
    merged = episodes(OTHERS)
    lines = [
        "## Flags outside the COVID-19 label",
        "",
        (
            f"The {len(OTHERS)} flags below are every flag without the COVID-19 label: {len(UNLABELLED)} carry no label "
            f"and {len(FORMAT)} coincide with a change of reporting format. Each is a shift in the recorded cause "
            "structure and a candidate for a change in coding or certification. The stored answers cannot say which "
            "flags are coding changes, and the columns after the share are there to help a reader judge each one."
        ),
        "",
        (
            "Some of these flags are mortality events, as the Summary shows for the external causes chapter. "
            f"{sum(2020 <= y <= 2022 for y in ends)} of the {len(UNLABELLED)} flags without a label end in 2020, 2021 "
            "or 2022, years in which METHOD.md expects COVID-19 to move chapter U00-U99, and "
            f"{either} have one of their two years there."
        ),
        "",
        "How to read the columns:",
        "",
        (
            "- Share and change: the chapter's share of registered deaths in the two years, and the change in "
            "percentage points. The table is sorted by the size of the change."
        ),
        (
            "- Leading code in the end year: the code with the most deaths in the chapter in the end year, its share "
            "of the chapter's deaths, and the WHO title of its three-character category. List 104 reports codes with "
            "four characters and list 103 with three, so the same cause holds a smaller share under list 104. Under "
            "list 101 a chapter is one category of the condensed list, and the cell says so. For a fall, the end "
            "year comes after whatever had raised the share, so the code that explains it is in the row of the rise."
        ),
        (
            "- All-cause deaths: the change in all registered deaths between the two years. A large change points to "
            "a mortality event or to a change in how completely deaths are registered."
        ),
        (
            "- Largest opposite move: the other chapter whose share moved most in the opposite direction between the "
            "same two years, in percentage points."
        ),
        (
            "- Last year of data: the chapter's share in the last year the country reports. The change persists when "
            "at least half of it is still there in that year. A flag whose end year is the last year of data cannot "
            "be judged."
        ),
        (
            '- Format change: the cause lists of the two years when they differ. This is the label "cause list '
            'changed" of METHOD.md, kept as fixed there and read as a coincidence in time. Under each list the 20 '
            f"chapters add up to the all-cause total (exactly in {exact:,} of the {len(TOTALS):,} country-years; the "
            f"largest gap is {pct(gap)}, in {COUNTRY_NAMES[gap_iso3]} in {gap_year}). In "
            f"`data/derived/leading_codes.csv`, {lengths[('103', 3)]:,} of the {n103:,} codes under list 103 have "
            f"three characters, and of the {n104:,} codes under list 104, {lengths[('104', 4)]:,} have four characters "
            f"and {lengths[('104', 3)]:,} have three. A change of list changes the detail inside a chapter and does "
            "not by itself move the chapter's share."
        ),
        "",
        "### Episodes",
        "",
        (
            "A drift is tested for every pair of years five apart, so one lasting change raises several flags. Flags "
            "of one country and chapter whose year spans overlap or share a year are merged here into one episode. "
            f"The {len(OTHERS)} flags form {len(merged)} episodes in {len({(e[0]['iso3'], e[0]['chapter']) for e in merged})} "
            f"country-chapter series of {len({e[0]['iso3'] for e in merged})} countries. Taken alone, the "
            f"{len(UNLABELLED)} flags without a label form {len(episodes(UNLABELLED))} episodes in "
            f"{len({(f['iso3'], f['chapter']) for f in UNLABELLED})} series of "
            f"{len({f['iso3'] for f in UNLABELLED})} countries."
        ),
        "",
        "![Every series with a flag outside the COVID-19 label](figures/flagged_series.png)",
        "",
        "| Country | Chapter | Years | Steps | Drifts | Share, first to last year | Lowest and highest share | Format change |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for episode in sorted(merged, key=lambda e: (COUNTRY_NAMES[e[0]["iso3"]], e[0]["chapter"], e[0]["y0"])):
        iso3, code = episode[0]["iso3"], episode[0]["chapter"]
        first, last = min(f["y0"] for f in episode), max(f["y1"] for f in episode)
        inside = [p.share for year, p in POINTS[(iso3, code)].items() if first <= year <= last]
        kinds = Counter(f["kind"] for f in episode)
        lines.append(
            f"| {COUNTRY_NAMES[iso3]} | {chapter(code)} | {first}-{last} | {kinds['step']} | {kinds['drift']} | "
            f"{pct(POINTS[(iso3, code)][first].share)} to {pct(POINTS[(iso3, code)][last].share)} | "
            f"{pct(min(inside))} and {pct(max(inside))} | {'yes' if any(format_change(f) for f in episode) else ''} |"
        )
    lines += [
        "",
        "### Flags",
        "",
        (
            "| Country | Chapter | Kind | Years | Share | Change (points) | Leading code in the end year | "
            "All-cause deaths | Largest opposite move | Last year of data | Format change |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for f in sorted(OTHERS, key=lambda f: (-abs(f["change"]), COUNTRY_NAMES[f["iso3"]], f["chapter"], f["y0"])):
        lines.append(
            f"| {COUNTRY_NAMES[f['iso3']]} | {chapter(f['chapter'])} | {f['kind']} | {f['y0']}-{f['y1']} | {shares(f)} | "
            f"{f['change']:+.1f} | {leading_cell(f['iso3'], f['chapter'], f['y1'])} | {all_cause_change(f):+.1%} | "
            f"{opposite_move(f)} | {last_year_cell(f)} | {format_change(f)} |"
        )
    by_chapter = Counter(f["chapter"] for f in OTHERS)
    top, top_n = by_chapter.most_common(1)[0]
    lines += [
        "",
        (
            f"By chapter, the {len(OTHERS)} flags are: "
            + ", ".join(f"{CHAPTER_NAMES[code]} ({n})" for code, n in by_chapter.most_common())
            + f". {CHAPTER_NAMES[top].capitalize()} causes ({top}) are flagged most often, with {top_n} of the "
            f"{len(OTHERS)} flags. The circulatory chapter has more year-on-year changes of at least "
            f"{STEP_MIN * 100:.0f} points that pass the noise condition ({large_changes('I00-I99')[1]}, against "
            f"{large_changes(top)[1]} in {top}), and the step rule flags none of them (see Limits)."
        ),
    ]
    return lines


def g93(year: int) -> tuple[int, int]:
    rows = LEADING[("KAZ", "G00-G99", year)]
    return sum(int(r["deaths"]) for r in rows if r["code"].startswith("G93")), POINTS[("KAZ", "G00-G99")][year].deaths


def known_case_flags() -> list[dict]:
    iso3, code, first, last = KNOWN_CASE
    return [f for f in FLAGS if (f["iso3"], f["chapter"]) == (iso3, code) and first <= f["y0"] and f["y1"] <= last]


def known_case_section() -> list[str]:
    iso3, code, first, last = KNOWN_CASE
    inside = known_case_flags()
    series = [f for f in FLAGS if (f["iso3"], f["chapter"]) == (iso3, code)]
    (g13, all13), (g18, all18) = g93(2013), g93(2018)
    lists = {year: p.icd_list for year, p in POINTS[(iso3, code)].items()}
    last_101 = max(year for year, icd_list in lists.items() if icd_list == "101")
    return [
        f"## Check on one known case: {COUNTRY_NAMES[iso3]}, {code}",
        "",
        (
            f"METHOD.md required the scan to flag {COUNTRY_NAMES[iso3]}'s {CHAPTER_NAMES[code]} chapter between {first} "
            f"and {last} before any other result was read. {len(inside)} flags lie inside that window:"
        ),
        "",
        *[
            f"- {f['kind']} {f['y0']}-{f['y1']}, {shares(f)}, labelled as coinciding with a change of reporting format "
            f"(list {format_change(f)})."
            for f in inside
        ],
        "",
        (
            f"The series has {len(series) - len(inside)} more flags that reach outside the window, and all "
            f"{len(series)} are in the table of flags. The author knew the case before METHOD.md was written, so "
            f"this is a check on one known case: the data of {listing([COUNTRY_NAMES[c] for c in EARLIER_ANALYSIS])} "
            "had been pulled for an earlier analysis (`IskakovDamir/central-asia-yll`), and the Why section of "
            "METHOD.md names the shift. The check shows that the rules can find a shift of this size in one series "
            "that was known in advance, and it leaves open how often they miss one."
        ),
        "",
        (
            f'METHOD.md describes the shift as mainly G93 ("{TITLES["G93"]}"). The stored answers give the detail '
            f"only from 2013, because {COUNTRY_NAMES[iso3]} reported under list 101 until {last_101}. In 2013 (list "
            f"{lists[2013]}) G93 holds {g13:,} of the {all13:,} deaths of the chapter "
            f"({pct(g13 / all13)}). In 2018 (list {lists[2018]}) the G93 codes among the 20 leading codes of the chapter "
            f"hold {g18:,} of {all18:,} ({pct(g18 / all18)}); codes outside the 20 leading ones are not stored, so "
            "this share is a lower bound."
        ),
    ]


def two_cases_section() -> list[str]:
    rus = POINTS[("RUS", "G00-G99")]
    drift_change, drift_year = max((rus[y].share - rus[y - 5].share, y) for y in rus if y - 5 in rus)
    step_change, step_year = max((rus[y].share - rus[y - 1].share, y) for y in rus if y - 1 in rus)
    rus_flags = [f for f in FLAGS if (f["iso3"], f["chapter"]) == ("RUS", "G00-G99")]
    assert not rus_flags and not is_drift(rus[2012], rus[2017])
    gbr = [f for f in FLAGS if (f["iso3"], f["chapter"]) == ("GBR", "F00-F99")]
    assert len(gbr) == 1, gbr
    (f,) = gbr
    codes = {y: {r["code"]: int(r["deaths"]) for r in LEADING[("GBR", "F00-F99", y)]} for y in (f["y0"], f["y1"])}
    f01 = {y: sum(d for c, d in codes[y].items() if c.startswith("F01")) for y in codes}
    return [
        "## Two cases that were not used to write the method",
        "",
        (
            "This section was added on 2026-12-09, after the report, and is exploratory. The review of the first version, made by an "
            "AI model (Claude) run as a separate reviewer, named two series to test the rules on. Neither belongs to the "
            f"{len(EARLIER_ANALYSIS)} countries whose data the author had seen before METHOD.md was written."
        ),
        "",
        (
            f"- {COUNTRY_NAMES['RUS']}, G00-G99: missed. The chapter's share of registered deaths rises from "
            f"{pct(rus[2012].share, 2)} in 2012 to {pct(rus[2017].share, 2)} in 2017, which is "
            f"{rus[2017].share / rus[2012].share:.1f} times the earlier share and a change of "
            f"{(rus[2017].share - rus[2012].share) * 100:.2f} points. A drift needs at least {DRIFT_MIN * 100:.1f} points. "
            f"The largest five-year change in the series is {drift_change * 100:.2f} points ({drift_year - 5}-{drift_year}) "
            f"and the largest one-year change is {step_change * 100:.2f} points ({step_year - 1}-{step_year}), under "
            f"the {STEP_MIN * 100:.1f} points of a step, so the scan raises no flag for this series. "
            f"The country reports under list 101 in every year ({min(rus)}-{max(rus)}), where the chapter is one "
            "category, so the stored answers hold no code inside it and cannot say what the rise consists of."
        ),
        (
            f"- {COUNTRY_NAMES['GBR']}, F00-F99: found. The scan flags a {f['kind']} in {f['y0']}-{f['y1']}, "
            f'{shares(f)}, with no label. Between the two years the deaths coded to F03 ("{TITLES["F03"]}") go from '
            f"{codes[f['y0']]['F03']:,} to {codes[f['y1']]['F03']:,} and those coded to F01 from {f01[f['y0']]:,} to "
            f"{f01[f['y1']]:,} among the 20 leading codes of the chapter. The Office for National Statistics describes "
            "a 2011 update to the framework used to code causes of death that increased the number of deaths coded to "
            f"dementia (Leading causes of death, UK: 2001 to 2018, released 27 March 2020, {ONS_URL})."
        ),
        "",
        (
            "One of the two cases is missed, and two cases are too few to estimate how often the scan misses a change "
            "of this kind. The Limits section measures the reasons for a miss."
        ),
    ]


def covid_section() -> list[str]:
    with_flag = {f["iso3"] for f in COVID}
    without = sorted(set(COUNTRY_YEARS) - with_flag, key=COUNTRY_NAMES.get)
    ended = [c for c in without if COUNTRY_YEARS[c][-1] < 2020]
    zero, below = [], []
    for iso3 in without:
        u = {y: p for y, p in POINTS[(iso3, "U00-U99")].items() if y >= 2020}
        if u and not any(p.deaths for p in u.values()):
            zero.append(iso3)
        elif u:
            below.append(iso3)
    assert len(ended) + len(zero) + len(below) == len(without)
    lines = [
        "## Flags labelled as expected for COVID-19",
        "",
        (
            f"{len(COVID)} flags in chapter U00-U99 in 2020-2023 carry the label, in {len(with_flag)} countries and "
            f"{len(episodes(COVID))} episodes. {sum(FORMAT_LABEL in f['labels'] for f in COVID)} of them also coincide "
            f"with a change of reporting format. {len(without)} of the {len(COUNTRY_YEARS)} scanned countries have no "
            f"such flag, for {sum(bool(group) for group in (ended, below, zero))} different reasons."
        ),
        "",
        (
            f"- {len(ended)} have no ICD-10 data after 2019: "
            + listing([f"{COUNTRY_NAMES[c]} (last year {COUNTRY_YEARS[c][-1]})" for c in ended])
            + "."
        ),
    ]
    for iso3 in below:
        u = POINTS[(iso3, "U00-U99")]
        years = [y for y in sorted(u) if y >= 2020]
        step = max(abs(u[y].share - u[y - 1].share) for y in years if y - 1 in u)
        drift = max(abs(u[y].share - u[y - 5].share) for y in years if y - 5 in u)
        lines.append(
            f"- {COUNTRY_NAMES[iso3]} reports deaths in U00-U99 that stay under the thresholds. Their share of "
            "registered deaths is "
            + listing([f"{pct(u[y].share, 2)} in {y}" for y in years])
            + f". The largest one-year change is {step * 100:.2f} points and the largest five-year change is "
            f"{drift * 100:.2f} points, against thresholds of {STEP_MIN * 100:.1f} and {DRIFT_MIN * 100:.1f}."
        )
    for iso3 in zero:
        years = [y for y in COUNTRY_YEARS[iso3] if y >= 2020]
        rise = TOTALS[(iso3, 2020)] / TOTALS[(iso3, 2019)] - 1
        flagged = [f for f in OTHERS if f["iso3"] == iso3 and (f["y0"], f["y1"]) == (2019, 2020)]
        assert flagged, iso3
        lines.append(
            f"- {COUNTRY_NAMES[iso3]}'s files hold no death under U00-U99 in any year from {years[0]} to {years[-1]}. "
            f"Registered deaths from all causes rose by {pct(rise)} from 2019 to 2020. Between those two years the "
            "scan flags "
            + listing(
                [
                    f"{chapter(f['chapter'])}, {shares(f)}, with the leading code of 2020 being "
                    f"{leading_cell(iso3, f['chapter'], 2020)}"
                    for f in flagged
                ]
            )
            + "."
        )
    lines += [
        "",
        (
            f"The zeros of {listing([COUNTRY_NAMES[c] for c in zero])} are a finding of the scan. Both countries "
            "registered more deaths in 2020 than in 2019 and recorded none of them under U00-U99, and the flags above "
            "show which chapters grew. The stored answers cannot show how many of those deaths were deaths from "
            "COVID-19."
        ),
    ]
    return lines


def limits_section() -> list[str]:
    circulatory, neoplasms = large_changes("I00-I99"), large_changes("C00-D48")
    median = statistics.median(p.share for k, series in POINTS.items() if k[1] == "I00-I99" for p in series.values())
    drifts = large_changes("I00-I99", "drift")
    low, high = Point("", 0, "", "", 40_000, 1_000_000), Point("", 0, "", "", 65_000, 1_000_000)
    assert is_step(low, high) and not is_step(high, low)
    gaps = gap_steps()
    gap_countries = sorted(
        (c for c, years in COUNTRY_YEARS.items() if any(b - a > 1 for a, b in pairwise(years))), key=COUNTRY_NAMES.get
    )
    moved = [f for f in FLAGS if abs(all_cause_change(f)) >= 0.10]
    under = sorted({r["iso3"] for r in CAVEATS if "under-registration" in r["caveat"]})
    (caveat,) = {r["caveat"] for r in CAVEATS if "under-registration" in r["caveat"]}
    general = Counter(r["caveat"] for r in CAVEATS).most_common(1)[0]
    assert general[1] == len(COUNTRY_YEARS)
    other_lists = [r for r in SKIPPED if r["reason"].startswith("list")]
    return [
        "## Limits",
        "",
        "Stated in METHOD.md before the data were pulled:",
        "",
        (
            "- Shares move together: when one chapter falls, the others rise. A flag in a large chapter is read with the "
            "chapters that moved against it in the same years, which the column of the largest opposite move shows."
        ),
        "- The scan sees chapters only; a shift between codes inside a chapter is invisible to it.",
        "- In small countries only large shifts pass the noise condition of METHOD.md.",
        "",
        "Added after the report, on 2026-12-09 (the measurements are exploratory):",
        "",
        (
            "- The step rule does not reach large chapters. A step needs a change of at least half the earlier share, "
            f"and the median share of the circulatory chapter (I00-I99) is {pct(median)}, so a step there needs a "
            f"change of about {median * 50:.0f} points in one year. The step rule flags {circulatory[0]} of the "
            f"{circulatory[1]} year-on-year changes of at least {STEP_MIN * 100:.0f} points in I00-I99 that pass the "
            f"noise condition, and {neoplasms[0]} of the {neoplasms[1]} in neoplasms (C00-D48). The drift rule asks "
            f"for a doubling or a halving and has the same blind spot: it flags {drifts[0]} of the {drifts[1]} "
            f"five-year changes of at least {DRIFT_MIN * 100:.0f} points in I00-I99 that pass the noise condition."
        ),
        (
            f"- The relative part of the step rule is asymmetric. A rise from {pct(low.share, 0)} to {pct(high.share)} "
            f"is more than half of the earlier share and is flagged, while the fall from {pct(high.share)} to "
            f"{pct(low.share, 0)} is less than half of the earlier share and is left out. {mirror_falls()} year-on-year "
            "falls in the data stay unflagged although the same two shares in the opposite order would be a step."
        ),
        (
            "- The step rule compares consecutive calendar years and the drift rule years exactly five apart, so a "
            f"change across a gap in the reported years can escape both. {len(gap_countries)} "
            f"countries have such gaps ({listing([COUNTRY_NAMES[c] for c in gap_countries])}). Across them, "
            f"{len(gaps)} changes between neighbouring reported years meet all three conditions of a step and raise "
            "no step flag: "
            + "; ".join(
                f"{COUNTRY_NAMES[a.iso3]} {a.chapter} {a.year}-{b.year} ({pct(a.share)} to {pct(b.share)})"
                for a, b in sorted(gaps, key=lambda pair: (COUNTRY_NAMES[pair[0].iso3], pair[0].chapter, pair[0].year))
            )
            + "."
        ),
        (
            "- Shares are for all ages and both sexes and are not age-standardised. A change in the age structure of "
            "the people who die moves the shares without any change in coding."
        ),
        (
            "- A change in how completely deaths are registered moves the shares, because the deaths that enter or "
            f"leave registration have their own cause structure. {len(moved)} of the {len(FLAGS)} flags, and "
            f"{sum(f in OTHERS for f in moved)} of the {len(OTHERS)} outside the COVID-19 label, compare two years "
            "whose all-cause registered deaths differ by 10% or more."
        ),
        f"- The stored answers of all {general[1]} countries carry this caveat:",
        "",
        f"  > {general[0]}",
        "",
        f"  The answers of {listing([COUNTRY_NAMES[c] for c in under])} carry a second one:",
        "",
        f"  > {caveat}",
        "",
        (
            f"  {sum(f['iso3'] in under for f in OTHERS)} of the {len(OTHERS)} flags outside the COVID-19 label are in "
            "these countries."
        ),
        (
            f"- The COVID-19 label covers {min(f['y1'] for f in COVID)}-{max(f['y1'] for f in COVID)} as fixed in "
            "METHOD.md; a fall in chapter U00-U99 after that is listed without a label, and a pandemic-year change in "
            "any other chapter carries no label either."
        ),
        (
            f"- {len(other_lists)} country-years in WHO's ICD-10 files are outside the scan because they are reported "
            f"under lists {listing(sorted({r['icd_list'] for r in other_lists}))}, which METHOD.md does not name (see "
            "Coverage in the Summary)."
        ),
    ]


def summary() -> list[str]:
    merged = episodes(OTHERS)
    inside = known_case_flags()
    rus, (gbr,) = POINTS[("RUS", "G00-G99")], [f for f in FLAGS if (f["iso3"], f["chapter"]) == ("GBR", "F00-F99")]
    circulatory, neoplasms = large_changes("I00-I99"), large_changes("C00-D48")
    return [
        "## Summary",
        "",
        coverage(),
        (
            f"- Flags: {len(FLAGS)} in total. {len(COVID)} fall in chapter U00-U99 in 2020-2023 and carry the label "
            f"that METHOD.md fixed as expected for COVID-19. The other {len(OTHERS)} are the subject of this report: "
            f"{len(UNLABELLED)} carry no label and {len(FORMAT)} coincide with a change of reporting format. Merged "
            f"into episodes, the {len(OTHERS)} flags are {len(merged)} episodes in "
            f"{len({(e[0]['iso3'], e[0]['chapter']) for e in merged})} country-chapter series of "
            f"{len({e[0]['iso3'] for e in merged})} countries."
        ),
        f"- {mortality_events()}",
        (
            f"- Check on one known case: {COUNTRY_NAMES[KNOWN_CASE[0]]}'s {CHAPTER_NAMES[KNOWN_CASE[1]]} chapter is "
            f"flagged inside the window that METHOD.md names ({KNOWN_CASE[2]} to {KNOWN_CASE[3]}) by {len(inside)} "
            "flags, each of which coincides with a change of reporting format. The author knew this case before the "
            "method was written."
        ),
        (
            "- Two cases that were not used to write the method (added after the report): the scan finds the "
            f"{COUNTRY_NAMES['GBR']}'s F00-F99 ({gbr['kind']} {gbr['y0']}-{gbr['y1']}, {shares(gbr)}) and misses the "
            f"{COUNTRY_NAMES['RUS']}'s G00-G99, whose share rises from {pct(rus[2012].share, 2)} in 2012 to "
            f"{pct(rus[2017].share, 2)} in 2017, a change of {(rus[2017].share - rus[2012].share) * 100:.2f} points that "
            f"stays under the {DRIFT_MIN * 100:.1f} points of a drift."
        ),
        (
            f"- What the rules cannot see: {circulatory[0]} of the {circulatory[1]} year-on-year changes of at least "
            f"{STEP_MIN * 100:.0f} points in the circulatory chapter (I00-I99) and {neoplasms[0]} of the {neoplasms[1]} "
            "in neoplasms (C00-D48) are flagged, because a step must be at least half of the earlier share. The "
            "Limits section measures this and the other blind spots."
        ),
    ]


def report() -> str:
    lines = [
        "# Sudden shifts in the recorded cause-of-death structure across the WHO European Region: results",
        "",
        (
            "Generated by `scripts/report.py` from the tables under `data/`. The method was fixed in "
            "[METHOD.md](METHOD.md) before any data were pulled, and its amendment of 2026-12-09 records what changed "
            "in this report after a review by an AI model (Claude) run as a separate reviewer; no human expert has "
            "reviewed the report yet. A flag says that the share of registered deaths in an ICD-10 "
            "chapter changed faster than METHOD.md allows for one year (a step) or five years (a drift). A flag is a "
            "shift in the recorded cause structure and a candidate for a change in coding or certification. Some flags "
            "are mortality events, because a war, a disaster or an epidemic also moves a chapter's share within a "
            "year. For each flag the report gives the leading code of the chapter and the change in all-cause "
            "registered deaths, which help to tell a mortality event from a change in how deaths are recorded."
        ),
        "",
        *summary(),
        "",
        *data_section(),
        "",
        *flags_section(),
        "",
        *known_case_section(),
        "",
        *two_cases_section(),
        "",
        *covid_section(),
        "",
        *limits_section(),
    ]
    return "\n".join(lines) + "\n"


def readme_blocks() -> dict[str, str]:
    merged = episodes(OTHERS)
    rus, (gbr,) = POINTS[("RUS", "G00-G99")], [f for f in FLAGS if (f["iso3"], f["chapter"]) == ("GBR", "F00-F99")]
    circulatory = large_changes("I00-I99")
    top, top_n = Counter(f["chapter"] for f in OTHERS).most_common(1)[0]
    return {
        "findings": (
            f"The scan covers {len(TOTALS):,} country-years of {len(COUNTRY_YEARS)} countries and raises {len(FLAGS)} "
            f"flags: {len(COVID)} fall in chapter U00-U99 in 2020-2023 and are labelled as expected for COVID-19, and "
            f"the other {len(OTHERS)} merge into {len(merged)} episodes in "
            f"{len({(e[0]['iso3'], e[0]['chapter']) for e in merged})} country-chapter series of "
            f"{len({e[0]['iso3'] for e in merged})} countries. {mortality_events()} "
            f"{CHAPTER_NAMES[top].capitalize()} causes ({top}) are flagged most often, with {top_n} of the "
            f"{len(OTHERS)} flags. The rules have blind spots that the report measures: they flag {circulatory[0]} of "
            f"the {circulatory[1]} year-on-year changes of at least {STEP_MIN * 100:.0f} points in the circulatory "
            "chapter, and of two cases that were not used to write the method the scan finds one "
            f"({COUNTRY_NAMES['GBR']}, F00-F99, {gbr['y0']}-{gbr['y1']}) and misses one ({COUNTRY_NAMES['RUS']}, "
            f"G00-G99, {pct(rus[2012].share, 2)} of registered deaths in 2012 to {pct(rus[2017].share, 2)} in 2017)."
        ),
        "rebuild": (
            f"A rebuild from the same WHO files should reproduce the {len(MANIFEST):,} stored answers listed in "
            f"`data/manifest.csv`, the {len(TOTALS):,} country-years of `data/derived/chapter_shares.csv`, the "
            f"{len(SKIPPED)} country-years of `data/skipped.csv` and the {len(FLAGS)} flags of "
            "`data/derived/flags.csv`, with `chapter_shares.csv` and `flags.csv` identical byte for byte. Every stored "
            "answer includes its retrieval time, so the retrieval times and SHA-256 values of the manifest change."
        ),
    }


def readme(text: str) -> str:
    for name, body in readme_blocks().items():
        pattern = rf"(<!-- generated:{name} -->\n).*?(<!-- /generated:{name} -->)"
        text, count = re.subn(pattern, lambda m, body=body: f"{m.group(1)}{body}\n{m.group(2)}", text, flags=re.DOTALL)
        assert count == 1, f"README.md needs one generated:{name} block"
    return text


def amendment_numbers() -> list[str]:
    """Numbers that the amendment of METHOD.md quotes; --check fails if the text no longer holds them."""
    (g13, all13), (g18, all18) = g93(2013), g93(2018)
    reasons = Counter(r["reason"] for r in SKIPPED)
    return [
        f"{g13:,} of {all13:,}", pct(g13 / all13), f"{g18:,} of {all18:,}", pct(g18 / all18),
        f"{len(FLAGS)} flags", f"{len(FORMAT)} flags", f"{len(UNLABELLED)} flags", f"{len(SKIPPED)} country-years",
        f"{reasons['ICD-9 list']} under an ICD-9 list", f"{reasons['no data returned']} for which",
        f"the {sum(r['reason'].startswith('list') for r in SKIPPED)} above",
    ]  # fmt: skip


def main() -> None:
    outputs = {"REPORT.md": report(), "README.md": readme((ROOT / "README.md").read_text())}
    if "--check" in sys.argv:
        for name, text in outputs.items():
            if (ROOT / name).read_text() != text:
                raise SystemExit(f"{name} differs from a fresh render; run scripts/report.py")
        amendment = (ROOT / "METHOD.md").read_text().split("## Amendment of 2026-12-09")[1]
        missing = [number for number in amendment_numbers() if number not in amendment]
        if missing:
            raise SystemExit(f"the amendment of METHOD.md no longer holds the computed numbers {missing}")
        print("REPORT.md, README.md and the amendment of METHOD.md match the tables")
        return
    for name, text in outputs.items():
        (ROOT / name).write_text(text)
    print(
        f"REPORT.md: {len(FLAGS)} flags, {len(OTHERS)} outside the COVID-19 label in {len(episodes(OTHERS))} episodes"
    )


if __name__ == "__main__":
    main()
