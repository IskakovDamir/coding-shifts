# Data dictionary

Every table in this folder is written by a script of the repository. The stored answers of who-europe-mcp (`data/raw/`) stay out of the repository under WHO's conditions for the WHO Mortality Database, which are given in the README and in the Data section of REPORT.md.

## Conventions

- Deaths are registered deaths for both sexes together (including deaths with sex not stated) and all ages, as counts.
- A column whose name ends in `share` is a fraction between 0 and 1, rounded to five decimals. Multiply it by 100 to get the percentages of REPORT.md.
- `change_points` is a difference between two shares in percentage points, rounded to two decimals.
- `iso3` is the ISO 3166-1 alpha-3 code of the country. Country names in the report are those of the WHO Mortality Database country table (`src/shifts/names.py`).
- `chapter` is an ICD-10 chapter written as its code range, for example `G00-G99`. The 20 chapters are listed in METHOD.md.
- Years are calendar years of death registration as WHO's files give them.
- All-cause deaths have two column names for the same quantity: `all_deaths` in `chapter_shares.csv`, and `from_total` and `to_total` in `flags.csv`. The names were kept from the first release.

## Cause lists (`icd_list`, `from_list`, `to_list`)

WHO's files give every country-year under one cause list. The descriptions follow the documentation of who-europe-mcp and WHO's documentation of the files (Annex 2 and Table 10).

| Code | Meaning | In the scan |
|---|---|---|
| 101 | The condensed ICD-10 Mortality Tabulation List 1. The server rebuilds each ICD-10 chapter from the categories of this list, which have four-digit codes such as 1094. | yes |
| 103 | Detailed ICD-10 codes, reported with three characters, such as G93. A few rows carry a fourth character. | yes |
| 104 | Detailed ICD-10 codes, reported with four characters, such as G938 for G93.8, and with three where no fourth is given. | yes |
| 10M | Detailed ICD-10 codes with three and four characters that do not overlap, which WHO's documentation calls the "ICD10 3 and 4 (detailed) character list". who-europe-mcp reads it like lists 103 and 104 from release 0.1.4. The Netherlands used it for 1996 to 1999 and Sweden for 1997 and 1998. | yes, since the amendment of 2026-12-21 |
| UE1 | Portugal's special list for 2004 and 2005, with codes of its own such as CH09 for a chapter (Table 10 of WHO's documentation). The server answers no ICD-10 chapter question for it. | no |
| 09B | The ICD-9 Basic Tabulation List. | no |
| 09N | The ICD-9 list that some countries of the former USSR used. | no |

## `manifest.csv`

One row for each stored answer of who-europe-mcp, written by `src/shifts/server.py` during the pull.

| Column | Meaning |
|---|---|
| `path` | Path of the stored answer under `data/raw/`. |
| `sha256` | SHA-256 of the stored file, which includes the retrieval time. |
| `retrieved_at` | Time of the call, UTC, ISO 8601. |
| `tool` | Tool of who-europe-mcp that was called. |
| `arguments` | Arguments of the call as JSON: country, year, cause and sex. |
| `source_files` | WHO file the answer was computed from, followed by `@` and the Last-Modified date that WHO's server gave for it. |

The answers retrieved on 2026-12-08 come from commit 27571d0 of who-europe-mcp (package version 0.0.1) and those retrieved on 2026-12-20 (UTC) from release 0.1.4. The rows of the first date are byte for byte the manifest of the first scan, which a test checks.

## `skipped.csv`

One row for each country and year from 1990 to 2025 that the pull asked for and the scan leaves out, written by `scripts/pull_chapters.py`.

| Column | Meaning |
|---|---|
| `iso3`, `year` | Country and year. |
| `icd_list` | Cause list of the country-year, empty when the server returned no data. |
| `source_file` | WHO file that holds the country-year, empty when the server returned no data. |
| `reason` | One of the three values below. |

- `ICD-9 list`: the country-year is in WHO's ICD-9 file. METHOD.md leaves ICD-9 years out.
- `list in the ICD-10 files that METHOD.md does not name`: the country-year is in WHO's ICD-10 files under list UE1. In the first scan the years under list 10M had this value as well.
- `no data returned`: who-europe-mcp found no deaths for the country-year. Release 0.1.4 reads WHO's ICD-9 file for every year. The version of the first scan read it only up to 2010, so Greece 2011, 2012 and 2013, which are ICD-9 years, had this value in `first_scan/skipped.csv`.

## `refused.csv`

Chapter questions that the server refused because the condensed list 101 could not isolate the chapter. The columns are `iso3`, `year`, `icd_list`, `chapter` and `reason` (the server's message). The file has no rows: no chapter was refused.

## `derived/chapter_shares.csv`

One row for each scanned country, year and chapter, written by `scripts/scan.py`.

| Column | Meaning |
|---|---|
| `iso3`, `year`, `chapter` | Country, year and ICD-10 chapter. |
| `icd_list` | Cause list of the country-year: 101, 103, 104 or 10M. |
| `deaths` | Registered deaths in the chapter. |
| `all_deaths` | Registered deaths from all causes. |
| `share` | `deaths` divided by `all_deaths`, as a fraction. |

## `derived/flags.csv`

One row for each flag, written by `scripts/scan.py` under the rules of METHOD.md.

| Column | Meaning |
|---|---|
| `iso3`, `chapter` | Country and ICD-10 chapter. |
| `kind` | `step` for two consecutive years, `drift` for two years five apart. |
| `from_year`, `to_year` | The two years compared. REPORT.md calls `to_year` the end year. |
| `from_share`, `to_share` | The chapter's share of registered deaths in the two years, as fractions. |
| `change_points` | `to_share` minus `from_share`, in percentage points. |
| `from_deaths`, `to_deaths` | Registered deaths in the chapter in the two years. |
| `from_total`, `to_total` | Registered deaths from all causes in the two years. |
| `from_list`, `to_list` | Cause lists of the two years. |
| `labels` | Labels of METHOD.md, joined by `; `, or empty. |

The two labels are `expected: COVID-19`, for a flag in chapter U00-U99 whose end year is between 2020 and 2023, and `cause list changed (A to B)`, for a flag whose two years use different cause lists. REPORT.md words the second label as a flag that coincides with a change of reporting format.

## `derived/leading_codes.csv`

The codes with the most deaths in the chapter, for both years of every flag, copied from the `top_codes` of the stored answers by `scripts/scan.py`.

| Column | Meaning |
|---|---|
| `iso3`, `chapter`, `year` | Country, ICD-10 chapter and year. |
| `icd_list` | Cause list of the country-year. |
| `rank` | 1 for the code with the most deaths. The answers hold at most 20 codes for a chapter-year. |
| `code` | The code as WHO's file gives it. ICD-10 codes are written without the dot, so X349 is X34.9. Under list 101 the code is a category of that list. |
| `deaths` | Registered deaths under the code. |

A chapter-year without deaths has no rows. Under list 101 a chapter is one category, apart from U00-U99, which has three.

## `derived/caveats.csv`

The caveats in the source block of the stored all-causes answers, once for each country, copied by `scripts/scan.py`. The columns are `iso3` and `caveat` (the text as stored).

## `first_scan/`

The tables of the first scan (2026-12-08) that the amendment of 2026-12-21 changes or might have changed, kept byte for byte: `first_scan/flags.csv` and `first_scan/skipped.csv`, with the columns described above. The other tables of the first scan follow from the current ones: its rows of `chapter_shares.csv` are those whose `icd_list` is not 10M, and its manifest is the rows of `manifest.csv` retrieved on 2026-12-08. `tests/test_scan.py` checks all four against the SHA-256 values of the first release.

## `pull_check.csv`

The comparison of this repository with a complete pull made with who-europe-mcp 0.1.4 in a separate copy, written by `scripts/compare_pull.py`.

| Column | Meaning |
|---|---|
| `item` | What is compared: the number of stored answers, their retrieval times, how many answers to the same question give the same total, the same leading codes and the same cause list, the SHA-256 of each released table, and the countries whose answers carry WHO/Europe's note on under-registration. |
| `this_repository` | The value in this repository. |
| `complete_pull` | The value in the complete pull. |
| `same` | `yes` when the two values are equal. |

## `icd10_titles.csv`

Titles of the three-character ICD-10 categories that lead a flagged chapter-year, read from WHO's ICD-10 browser (version 2019) by `scripts/icd_titles.py`.

| Column | Meaning |
|---|---|
| `category` | Three-character ICD-10 category. |
| `title` | Title of the category in WHO's ICD-10 browser. |
| `source_url` | Address the title was read from. |
| `retrieved_at` | Time of the request, UTC, ISO 8601. |
