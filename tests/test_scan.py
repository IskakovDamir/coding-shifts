import csv
from fractions import Fraction

from shifts.scan import Point, flags, is_drift, is_step, labels
from shifts.server import ROOT

DERIVED = ROOT / "data" / "derived"


def point(year, deaths, total=100_000, chapter="G00-G99", icd_list="104", iso3="AAA"):
    return Point(iso3, year, icd_list, chapter, deaths, total)


def test_step_needs_size_relative_change_and_more_than_noise():
    assert is_step(point(2012, 3_000), point(2013, 6_000))  # +3 points, doubled, n large
    assert not is_step(point(2012, 3_000), point(2013, 4_500))  # +1.5 points: below 2
    assert not is_step(point(2012, 10_000), point(2013, 12_500))  # +2.5 points but only 25% relative
    # a small country: +3 points from 3% is within four standard errors when n is 500
    assert not is_step(point(2012, 15, total=500), point(2013, 30, total=500))


def test_drift_needs_five_points_and_doubling_or_halving():
    assert is_drift(point(2010, 1_000), point(2015, 8_000))
    assert not is_drift(point(2010, 10_000), point(2015, 16_000))  # +6 points but ratio 1.6
    assert is_drift(point(2010, 50_000), point(2015, 22_000))  # halved and -28 points


def test_labels_and_series():
    covid = labels(point(2019, 0, chapter="U00-U99"), point(2020, 5_000, chapter="U00-U99"))
    assert covid == ["expected: COVID-19"]
    assert labels(point(2012, 3_000, icd_list="101"), point(2013, 6_000, icd_list="103")) == [
        "cause list changed (101 to 103)"
    ]
    series = {("AAA", "G00-G99"): {y: point(y, d) for y, d in [(2010, 1_000), (2011, 1_100), (2012, 3_000),
                                                                 (2013, 6_000), (2015, 8_000)]}}  # fmt: skip
    found = {(f["kind"], f["from_year"], f["to_year"]) for f in flags(series)}
    assert ("step", 2012, 2013) in found and ("drift", 2010, 2015) in found
    assert ("step", 2014, 2015) not in found  # 2014 is missing


def test_step_boundaries():
    # size: at least 2.0 points, tested one death on either side of the threshold among 100,000 deaths
    assert is_step(point(2012, 3_000), point(2013, 5_001))
    assert not is_step(point(2012, 3_000), point(2013, 4_999))
    # relative part: the change is at least half of the earlier share (1/16 and 3/32 are exact in binary)
    assert is_step(point(2012, 4_000, total=64_000), point(2013, 6_000, total=64_000))
    assert not is_step(point(2012, 4_000, total=64_000), point(2013, 5_999, total=64_000))
    # an earlier share of zero passes the relative part
    assert is_step(point(2012, 0), point(2013, 2_001))
    assert not is_step(point(2012, 0), point(2013, 1_999))
    # noise: 3% to 6% is more than four standard errors of the difference with 1,600 deaths a year, and less with 1,500
    assert is_step(point(2012, 48, total=1_600), point(2013, 96, total=1_600))
    assert not is_step(point(2012, 45, total=1_500), point(2013, 90, total=1_500))


def test_step_is_asymmetric_between_a_rise_and_its_mirror_fall():
    # the relative part compares the change with the earlier share, which is the larger one in a fall
    assert is_step(point(2012, 4_000), point(2013, 6_500))
    assert not is_step(point(2012, 6_500), point(2013, 4_000))
    assert is_step(point(2012, 6_000), point(2013, 3_000))  # a fall of half the earlier share is flagged


def test_exact_threshold_depends_on_floating_point():
    # A change of exactly 2.0 points sits on the threshold. Shares are binary floating-point numbers, so it can land
    # on either side: 0.05 - 0.03 gives 0.020000000000000004 and 0.03 - 0.01 gives 0.019999999999999997.
    assert is_step(point(2012, 3_000), point(2013, 5_000))
    assert not is_step(point(2012, 1_000), point(2013, 3_000))


def test_drift_boundaries():
    # size: at least 5.0 points, tested one death on either side of the threshold among 100,000 deaths
    assert is_drift(point(2010, 2_000), point(2015, 7_001))
    assert not is_drift(point(2010, 2_000), point(2015, 6_999))
    # ratio: at least twice or at most half the earlier share (1/16 and 1/8 are exact in binary)
    assert is_drift(point(2010, 4_000, total=64_000), point(2015, 8_000, total=64_000))
    assert not is_drift(point(2010, 4_000, total=64_000), point(2015, 7_999, total=64_000))
    assert is_drift(point(2010, 8_000, total=64_000), point(2015, 4_000, total=64_000))
    assert not is_drift(point(2010, 8_000, total=64_000), point(2015, 4_001, total=64_000))
    # an earlier share of zero passes the ratio
    assert is_drift(point(2010, 0), point(2015, 5_001))
    # noise: 3% to 9% is more than four standard errors of the difference with 600 deaths a year, and less with 500
    assert is_drift(point(2010, 18, total=600), point(2015, 54, total=600))
    assert not is_drift(point(2010, 15, total=500), point(2015, 45, total=500))


def test_steps_need_consecutive_years_and_drifts_exactly_five():
    series = {("AAA", "G00-G99"): {y: point(y, d) for y, d in [(2010, 1_000), (2012, 6_000), (2016, 1_000)]}}
    assert flags(series) == []  # the pairs are two, four and six years apart
    series = {("AAA", "G00-G99"): {y: point(y, d) for y, d in [(2010, 1_000), (2011, 6_000), (2015, 6_500)]}}
    assert [(f["kind"], f["from_year"], f["to_year"]) for f in flags(series)] == [
        ("step", 2010, 2011),
        ("drift", 2010, 2015),
    ]


def test_covid_label_covers_end_years_2020_to_2023_in_chapter_u_only():
    for year, expected in [(2019, []), (2020, ["expected: COVID-19"]), (2023, ["expected: COVID-19"]), (2024, [])]:
        assert labels(point(year - 1, 0, chapter="U00-U99"), point(year, 5_000, chapter="U00-U99")) == expected
    assert labels(point(2019, 3_000, chapter="J00-J99"), point(2020, 6_000, chapter="J00-J99")) == []


def released_series():
    """The released chapter shares as the series the scan works on (deaths and totals are whole numbers there)."""
    series = {}
    with (DERIVED / "chapter_shares.csv").open(newline="") as handle:
        for r in csv.DictReader(handle):
            series.setdefault((r["iso3"], r["chapter"]), {})[int(r["year"])] = Point(
                r["iso3"], int(r["year"]), r["icd_list"], r["chapter"], float(r["deaths"]), float(r["all_deaths"])
            )
    return series


def test_released_flags_follow_from_released_chapter_shares():
    with (DERIVED / "flags.csv").open(newline="") as handle:
        released = list(csv.DictReader(handle))
    recomputed = [{key: str(value) for key, value in f.items()} for f in flags(released_series())]
    assert recomputed == released
    assert len(released) == 281


def test_exact_arithmetic_gives_the_same_decisions_on_the_released_shares():
    """No released pair of years sits where floating point and exact fractions disagree about a threshold."""

    def exact(a, b, kind):
        if not a.total or not b.total:
            return False
        sa, sb = Fraction(int(a.deaths), int(a.total)), Fraction(int(b.deaths), int(b.total))
        change, p = abs(sb - sa), (sa + sb) / 2
        beyond_noise = change**2 > 16 * p * (1 - p) * (Fraction(1, int(a.total)) + Fraction(1, int(b.total)))
        if kind == "step":
            return change >= Fraction(2, 100) and change >= sa / 2 and beyond_noise
        return change >= Fraction(5, 100) and (sb >= 2 * sa or sb <= sa / 2) and beyond_noise

    for points in released_series().values():
        for year, b in points.items():
            for kind, gap, test in (("step", 1, is_step), ("drift", 5, is_drift)):
                if year - gap in points:
                    assert test(points[year - gap], b) == exact(points[year - gap], b, kind), (b, kind)
