# coding-shifts

A scan of the countries of the WHO European Region for sudden shifts in the recorded structure of causes of death, built on [who-europe-mcp](https://github.com/IskakovDamir/who-europe-mcp) and the WHO Mortality Database. For each country and ICD-10 chapter the scan takes the chapter's share of registered deaths in every year and flags steps and drifts under rules that were fixed before the data were pulled. A flag is a shift in the recorded cause structure and a candidate for a change in coding or certification. The report gives, for every flag, what helps a reader to tell such a change from a mortality event.

## Findings

<!-- generated:findings -->
The first scan, made on 2026-12-08, covered 1,113 country-years and raised 281 flags. The amendment of 2026-12-21 adds 6 country-years under list 10M (Netherlands 1996-1999 and Sweden 1997-1998), which the first scan could not read. They add no flag, so the extended scan covers 1,119 country-years of 51 countries and raises the same 281 flags: 192 fall in chapter U00-U99 in 2020-2023 and are labelled as expected for COVID-19, and the other 89 merge into 39 episodes in 33 country-chapter series of 21 countries. Some flags are mortality events: in the external causes chapter (V01-Y98) the leading code of the end year holds 2,686 of 3,826 deaths in Armenia in 2020 (code Y36.2, in the category "Operations of war"), 1,329 of 3,611 deaths in Israel in 2023 (code Y36.9, in the category "Operations of war") and 46,000 of 64,540 deaths in Turkey in 2023 (code X34.9, in the category "Victim of earthquake"). Ill-defined causes (R00-R99) are flagged most often, with 47 of the 89 flags. The rules have blind spots that the report measures: they flag 0 of the 107 year-on-year changes of at least 2 points in the circulatory chapter, and of two cases that were not used to write the method the scan finds one (United Kingdom, F00-F99, 2010-2011) and misses one (Russian Federation, G00-G99, 0.97% of registered deaths in 2012 to 5.62% in 2017).
<!-- /generated:findings -->

The full results, the cases the scan misses and the limits of the rules are in [REPORT.md](REPORT.md). The paragraph above is written by `scripts/report.py` from the released tables.

## What is here

- [METHOD.md](METHOD.md): the method, committed before any data were pulled. Its text is not edited; everything that was added or reworded later is in the dated amendments at its end. The amendment of 2026-12-21 adds the six country-years under list 10M that the first scan could not read and records the result.
- [REPORT.md](REPORT.md): the results, generated from the tables by `scripts/report.py`.
- `data/`: the released tables, with every column described in [data/README.md](data/README.md). `data/manifest.csv` lists every stored server answer with its retrieval time and SHA-256, `data/derived/chapter_shares.csv` holds the chapter shares for every country and scanned year, `data/derived/flags.csv` holds every flag with the numbers behind it, and `data/skipped.csv` lists the country-years that the scan leaves out with the reason. `data/first_scan/` keeps the tables of the first scan that the amendment of 2026-12-21 changes, and `data/pull_check.csv` compares the stored answers with a complete pull made with who-europe-mcp 0.1.4.
- `figures/flagged_series.png`: every country-chapter series with a flag outside the COVID-19 label, drawn by `scripts/figures.py`.
- `scripts/` and `src/shifts/`: the pull, the scan with the fixed rules, the report, the figure and the comparison of two pulls. `tests/` recomputes the flags from the released chapter shares, tests the rules at their thresholds, and checks that the first scan is the extended scan without list 10M.

## Data and conditions of use

The data are registered deaths by cause from the WHO Mortality Database (World Health Organization, Geneva, https://www.who.int/data/data-collection-tools/who-mortality-database), read through who-europe-mcp. The Data section of REPORT.md gives the retrieval date, the date of WHO's files and the citation.

WHO's conditions for these files apply to this repository and to anyone who reuses its tables. WHO is acknowledged as the source of the data. Anyone who wants the files is referred to WHO, which keeps them up to date, and the files and the stored answers are kept out of this repository for that reason. The data are not used commercially. The analyses, interpretations and conclusions are those of the author, Damir Iskakov, and WHO is responsible only for providing the original data.

## Reproduce

```bash
uv sync --extra test --extra figures     # installs the versions pinned in uv.lock
uv run pytest
uv run python scripts/pull_chapters.py   # about 20 minutes for the first pull; downloads WHO's files through who-europe-mcp
uv run python scripts/scan.py            # stops if the validation case of METHOD.md fails
uv run python scripts/report.py
uv run python scripts/figures.py
```

<!-- generated:rebuild -->
A rebuild from the same WHO files should reproduce the 23,499 stored answers listed in `data/manifest.csv`, the 1,119 country-years of `data/derived/chapter_shares.csv`, the 789 country-years of `data/skipped.csv` and the 281 flags of `data/derived/flags.csv`. Every stored answer includes its retrieval time, so the retrieval times and SHA-256 values of the manifest change. The stored answers of the first scan came from an earlier version of who-europe-mcp, and a complete pull with the pinned release 0.1.4 on 2026-12-20 gave `derived/chapter_shares.csv`, `derived/flags.csv`, `derived/leading_codes.csv`, `skipped.csv` and `refused.csv` identical byte for byte and a different `derived/caveats.csv`, because that release attaches WHO/Europe's note on under-registration to more countries (`data/pull_check.csv`).
<!-- /generated:rebuild -->

`scripts/pull_chapters.py --new-only` asks only for the country-years that have no stored answer and keeps the others as they are; the amendment of 2026-12-21 added its six country-years in this way. `scripts/compare_pull.py PATH` compares the stored answers and tables with those of another copy of the repository and writes `data/pull_check.csv`.

WHO updates its files over time, so a later pull can return other counts and other flags. Every row of `data/manifest.csv` names the WHO file it was computed from and the date WHO's server gave for that file. A new pull that shows another date there has read newer files, and its counts can differ from the committed tables. The pinned version of who-europe-mcp is in `pyproject.toml` and `uv.lock`: release 0.1.4 from PyPI since 2026-12-21. The answers of the first scan came from commit 27571d0 of who-europe-mcp (package version 0.0.1, before its first release).

Two checks need no pull. `uv run pytest` recomputes the flags from `data/derived/chapter_shares.csv` and compares them with `data/derived/flags.csv`, and checks that the tables without list 10M are those of the first scan. `uv run python scripts/report.py --check` renders REPORT.md and the generated paragraphs of this file again and fails if they differ from the committed text. `scripts/icd_titles.py` fetches the titles of ICD-10 categories from WHO's ICD-10 browser and is needed only when the leading codes change.

## How AI was used

This analysis was made with Claude Code, an AI coding agent made by Anthropic. Claude Code wrote most of the code, ran the analysis and drafted the text. Damir Iskakov set the question, chose the sources, the periods and the comparisons, and is responsible for the content. Separate Claude agents reviewed the work, and the dated amendments record what they found. Claude Code also made the amendment of 2026-12-21: the decision on which country-years enter, the pull, the comparison of the two pulls and the changes to the report. No human expert has reviewed it yet.

## Licence

Code: MIT. The tables are derived from the WHO Mortality Database and fall under WHO's conditions above.
