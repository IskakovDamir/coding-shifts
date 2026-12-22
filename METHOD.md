# Sudden shifts in cause-of-death coding across the WHO European Region: method

Written 2026-12-08, before any data for this scan were pulled or looked at. This file is the first commit of the repository; later changes are added as dated amendments at the end, and the text above them is not edited.

## Why

The Central Asia analysis (`IskakovDamir/central-asia-yll`) found that from 2011 Kazakhstan recorded a fast-growing share of deaths under nervous system codes, mainly G93, while circulatory deaths fell (described for 2014-2022 by Aimyshev et al., BMC Public Health 2025). A change like this alters what a country's death statistics seem to say about its causes of death, and a reader of the statistics has no easy way to see it. This scan looks for changes of the same kind in every country of the WHO European Region, so that anyone who uses these statistics can check a country before reading its trends.

## Question

In which countries of the WHO European Region, and in which years, does the share of registered deaths in an ICD-10 chapter change faster than the population's health could plausibly change in one or a few years?

A flag says that the recorded cause structure changed. It does not say why: a new certification rule, a new coding practice, a change of cause list, an epidemic or a real change in health can all produce one, and the output names what it can (a change of cause list in the same years, the COVID-19 pandemic) and leaves the rest to people who know the country.

## Data

- Countries: the 53 member states of the WHO European Region, with the WHO Mortality Database codes in `who-europe-mcp`'s country table.
- Years: every year in which a country reports ICD-10 data to the WHO Mortality Database (cause lists 101, 103 and 104). ICD-9 years are left out, so the switch from ICD-9 to ICD-10 is outside the scan.
- Measure: registered deaths, both sexes, all ages, by ICD-10 chapter, from `who-europe-mcp`'s `get_deaths_by_age`, with every answer stored and listed in a manifest with its retrieval time and SHA-256, as in the Central Asia analysis.
- Chapters (ICD-10 underlying cause): A00-B99, C00-D48, D50-D89, E00-E90, F00-F99, G00-G99, H00-H59, H60-H95, I00-I99, J00-J99, K00-K93, L00-L99, M00-M99, N00-N99, O00-O99, P00-P96, Q00-Q99, R00-R99, V01-Y98 and U00-U99. In years with the condensed list 101, a chapter that the server cannot rebuild from the list's categories is missing for that year.

## What counts as a shift

For a country c, chapter k and year t, the share is s(c,k,t), deaths in the chapter divided by all registered deaths, and n(c,t) is the number of registered deaths.

- **Step.** Two consecutive years t-1 and t, both with data, where all three hold: the share changes by at least 2.0 percentage points; the change is at least half of the earlier share (or the earlier share is zero); and the change exceeds four standard errors of a difference between two proportions, sqrt(p(1-p)(1/n(t-1) + 1/n(t))) with p the mean of the two shares. The last condition keeps the noise of small countries out.
- **Drift.** Two years t-5 and t, both with data, where the share changes by at least 5.0 percentage points and the later share is at least twice or at most half the earlier one, with the same four-standard-error condition.
- Thresholds are fixed here and not tuned after the results are seen.

## Labels

- A flag in chapter U00-U99 for years from 2020 to 2023 is labelled "expected: COVID-19".
- A flag whose two years use different cause lists (for example 101 and 104) is labelled "cause list changed".
- Every flag lists the country, chapter, years, shares, death counts and labels.

## Validation before reading the results

The scan must flag Kazakhstan's chapter G00-G99 (as a step, a drift or both) between 2010 and 2016. If it does not, the method is revised in a dated amendment before any other result is read, and the revision is reported.

## Output

- A table of all flags, with the shares and counts behind each one.
- A table of chapter shares for every country and ICD-10 year, so that every flag can be checked.
- A short write-up that lists the flags by country and chapter, states which are expected (COVID-19) or coincide with a change of cause list, and names, without judging their cause, the ones that remain.

## Limits stated in advance

- Shares move when other chapters move: a fall in one chapter raises the others. A flag in a large chapter is read together with the chapters that moved against it in the same years.
- The scan sees chapters only. A shift between codes inside a chapter, for example between ischaemic heart disease and other heart disease, is invisible to it.
- Countries with few deaths can only show large shifts because of the noise condition.

## Amendment of 2026-12-09, after the report

An independent review of the first version of REPORT.md (commit f26811f) led to the changes below. The review was made by an AI model (Claude) run as a separate reviewer that was given the repository and not the reasoning behind it, at the author's request; no human expert has reviewed this work yet. The rules, the thresholds, the two labels, the stored answers and the 281 flags they produce are unchanged: `data/derived/chapter_shares.csv` and `data/derived/flags.csv` are byte for byte the files of the first version, and a test now recomputes the flags from the released chapter shares. Everything recorded here is either presentation of the same flags or analysis that was added after the results had been seen, and REPORT.md marks the second kind as added after the report and exploratory.

### Wording

The title and the text above speak of shifts in coding. A flag shows a shift in the recorded cause structure and is a candidate for a change in coding or certification. The stored answers show that some flags are mortality events, for example where one external cause code holds most of the deaths of chapter V01-Y98 in the end year. REPORT.md and README.md now use this wording, and the table of flags gives the leading code of the chapter in the end year and the change in all-cause registered deaths for every flag, so that a reader can tell the two apart.

### The label for a change of cause list

The label "cause list changed" stays as fixed above. REPORT.md words it as "coincides with a change of reporting format" and shows those 30 flags in the main table together with the 59 flags without a label. A change of list does not by itself move a chapter's share: lists 103 and 104 report ICD-10 codes at three and at four characters, the server rebuilds every chapter of the condensed list 101 from categories of that list, and under every list the chapters add up to the all-cause total. REPORT.md gives the counts behind this.

### Coverage

`scripts/pull_chapters.py` asked for every year from 1990 to 2025 and dropped a year without a record when the all-causes question failed or returned a list other than 101, 103 and 104. Eight country-years in WHO's ICD-10 files were dropped in this way: the Netherlands 1996-1999 and Sweden 1997-1998 under list 10M, for which who-europe-mcp has no all-causes code, and Portugal 2004-2005 under list UE1. They stay outside the scan, because the Data section above names lists 101, 103 and 104. The script now writes every country-year it leaves out to `data/skipped.csv` with its cause list, the WHO file that holds it and the reason, and REPORT.md derives its coverage sentence from that file.

The file was produced on 2026-12-09 by asking the server again for all causes only (`scripts/pull_chapters.py --skipped-only`), from the same WHO files as the pull of 2026-12-08, with no chapter pulled again. It holds 795 country-years: 428 under an ICD-9 list, 359 for which the server returned no data, and the 8 above. Albania and Monaco have no scanned year, which the same file shows. who-europe-mcp looks for ICD-9 data only up to 2010, so Greece 2011-2013, which the server's cached copy of WHO's ICD-9 file holds under list 09B, are among the 359; they are ICD-9 years and outside the scan in either case.

### The validation case

The validation above is a check on one known case. Three flags of Kazakhstan's G00-G99 lie inside the window from 2010 to 2016 (step 2012-2013, drift 2010-2015 and drift 2011-2016), and each of them carries the label for a change of cause list. The author knew the case before the rules were written: the answers for Kazakhstan, Kyrgyzstan, Tajikistan, Turkmenistan and Uzbekistan had been retrieved for `IskakovDamir/central-asia-yll` between 07:39 and 14:08 UTC on 2026-12-08 (the manifest of that repository), and this file was committed at 14:39 UTC on the same day. The check therefore shows that the rules can find one shift that was known in advance, and it says nothing about how often they miss one.

The Why section says that the shift is mainly G93. The stored answers give the precise shares. In 2013, the first year that Kazakhstan reports with detailed codes, G93 holds 2,193 of 8,355 deaths in G00-G99 (26.2%). In 2018 the G93 codes among the 20 leading codes that the answers store hold 9,944 of 17,336 (57.4%), which is a lower bound for the share of G93.

### Added after the report

None of the following was fixed in advance. The definitions were chosen after the flags had been seen, and they change no flag.

- Episodes. Flags of one country and chapter whose year spans overlap or share a year are merged into one episode, and REPORT.md reports episodes next to flags.
- Leading codes. `data/derived/leading_codes.csv` copies the leading codes that the stored answers hold for the chapter in both years of every flag. The titles of their ICD-10 categories were read from WHO's ICD-10 browser (version 2019) and are stored with their addresses in `data/icd10_titles.csv`.
- Two more columns in the table of flags. The largest opposite move is the other chapter whose share moved most against the flag between the same two years. A change persists when at least half of it is still there in the last year the country reports.
- Two cases that were not used to write the rules, named by the review: the Russian Federation's G00-G99 after 2012, which the scan misses because the five-year change stays under 5.0 points, and the United Kingdom's F00-F99 in 2010-2011, which the scan flags.
- Measurements of what the rules cannot see: year-on-year changes in large chapters that the relative part of the step rule excludes, the asymmetry of that part between rises and falls, changes across gaps in the reported years, and flags whose two years differ by 10% or more in all-cause registered deaths.
- The countries without a COVID-19 flag, sorted by reason, including Tajikistan and Uzbekistan, whose files hold no death under U00-U99.
- A data dictionary in `data/README.md`, and the caveats of the stored answers in `data/derived/caveats.csv`.

## Amendment of 2026-12-21, years that the server could not read before

This amendment and the work it describes were made with Claude Code, an AI coding agent, at the author's request. No human expert has reviewed it. The sections up to "How both results are kept" were committed before any chapter count of the country-years below was pulled for this repository. The 281 flags of the first scan were known at that point, so the decision on which years enter was made with the first result in view. The rules, the thresholds, the labels and the chapters are unchanged.

### What can be read now

The first scan used commit 27571d0 of who-europe-mcp (package version 0.0.1, before its first release). Release 0.1.4 of 2026-12-09 answers all causes for 11 country-years for which that version gave no total: the Netherlands 1996-1999 and Sweden 1997-1998 under list 10M, Portugal 2004-2005 under list UE1, and Greece 2011-2013 under the ICD-9 list 09B. The amendment of 2026-12-09 explains why they were missing.

WHO's files have not changed in between. On 2026-12-21 WHO's server gives the same Last-Modified dates for the six ICD-10 files as `data/manifest.csv` records for the first pull, all on 2 September 2026. The years added below are therefore read from the same version of WHO's files as the first scan.

### Which of them enter the scan

The Data section takes "every year in which a country reports ICD-10 data to the WHO Mortality Database (cause lists 101, 103 and 104)" and measures deaths by ICD-10 chapter with `get_deaths_by_age`. Read by the lists in the brackets alone, none of the 11 country-years enters, the scan stays as it was, and its result is the 281 flags of the first scan. The amendment of 2026-12-09 used that reading. This amendment goes back to the criterion that the brackets illustrate, ICD-10 data that the server can give by chapter, and applies it to each list.

- List 10M enters: the Netherlands 1996-1999 and Sweden 1997-1998. WHO's documentation of the files (Annex 2, field "List") describes it as the detailed ICD-10 list with three- and four-character codes, whose records are mutually exclusive. Its rows are ICD-10 codes like those of lists 103 and 104, and release 0.1.4 reads them in the same way.
- List UE1 stays outside: Portugal 2004-2005. It is a special list with codes of its own (Table 10 of the documentation), and the server refuses all 20 chapter questions of the Data section for both years. The list does hold totals for most chapters under codes such as CH09, so the years could be read by a hand-made translation of its codes. That translation would be a new rule, and no rule is added here.
- The ICD-9 years stay outside: Greece 2011-2013. The Data section leaves ICD-9 years out, and the server refuses all 20 chapter questions for them as well.

### What the new years can change

A flag depends on two years of one series. The six new years come before the first scanned year of their countries (2000 in the Netherlands, 1999 in Sweden), and the stored answers for all other years stay as they are. The new years can therefore add flags and cannot remove or change one. They add 12 pairs of years, each tested in 20 chapters: for the Netherlands the steps 1996-1997, 1997-1998, 1998-1999 and 1999-2000 and the drifts 1996-2001, 1997-2002, 1998-2003 and 1999-2004, and for Sweden the steps 1997-1998 and 1998-1999 and the drifts 1997-2002 and 1998-2003. A flag between list 10M and list 104 carries the label for a change of cause list.

### How both results are kept

The tables of the first scan that the new years change are kept byte for byte under `data/first_scan/`. The tables under `data/` hold the extended scan, and REPORT.md gives the result of the first scan next to it. Release 0.1.4 is used only for the country-years that had no stored answer. To check that the two versions of the server do not differ in what the scan uses, the complete pull is repeated with release 0.1.4 in a separate copy of the repository, and the outcome is given below.

### Result, written after the pull

The six country-years were pulled on 2026-12-20 between 20:15 and 20:16 UTC, shortly after midnight of 2026-12-21 in Almaty, with `scripts/pull_chapters.py --new-only`, which leaves every stored answer of the first scan as it is. The pull stored 126 answers, 21 for each country-year, and no chapter was refused. The 23,373 stored answers of the first scan and their rows in `data/manifest.csv` did not change.

The 12 pairs give 240 tests, and none of them reaches the size condition of a step or a drift. The largest one-year change is 1.19 points and the largest five-year change is 3.72 points, both in Sweden's circulatory chapter (1998-1999 and 1998-2003). Against the first scan, 0 flags appear, 0 disappear and 0 change. The extended scan covers 1,119 country-years and raises the same 281 flags, so `data/derived/flags.csv` keeps its bytes, and the 281 flags of the first scan are also the result of the extended scan. `data/skipped.csv` now lists 789 country-years: the six years under list 10M left it, and Greece 2011-2013 changed from "no data returned" to "ICD-9 list".

The complete pull with release 0.1.4, made in a separate copy of the repository on 2026-12-20 and compared by `scripts/compare_pull.py`, stored answers to the same 23,499 questions. All of them give the same total, the same leading codes and the same cause list as the answers of this repository, and `chapter_shares.csv`, `flags.csv`, `leading_codes.csv`, `skipped.csv` and `refused.csv` come out identical byte for byte. Only `caveats.csv` differs, because release 0.1.4 attaches WHO/Europe's note on under-registration to the answers of seven more scanned countries (Armenia, Azerbaijan, Bosnia and Herzegovina, Georgia, Montenegro, North Macedonia and Serbia) and adds to the note a sentence on how the server chose those countries. The released `caveats.csv` keeps the caveats of the stored answers, and REPORT.md names the other countries in its Limits. The comparison is stored in `data/pull_check.csv`.

REPORT.md now also cites the OECD's review of Kazakhstan's health system (OECD Reviews of Health Systems: Kazakhstan 2018, Box 1.2, https://doi.org/10.1787/9789264289062-en) in its section on the known case. The box described Kazakhstan's shift in 2018, and the Why section above did not cite it, because the source was found only on the night of 20 to 21 December 2026.
