from shifts.scan import Point, flags, is_drift, is_step, labels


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
