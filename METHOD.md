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
