"""Chapter shares and the step and drift flags of METHOD.md."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from shifts.server import RAW

STEP_MIN = 0.02  # percentage points as a fraction
STEP_RELATIVE = 0.5
DRIFT_MIN = 0.05
DRIFT_RATIO = 2.0
SE_MULTIPLE = 4.0
COVID_YEARS = range(2020, 2024)


@dataclass(frozen=True)
class Point:
    """One country, year and chapter."""

    iso3: str
    year: int
    icd_list: str
    chapter: str
    deaths: float
    total: float

    @property
    def share(self) -> float:
        return self.deaths / self.total if self.total else 0.0


def load(raw: Path = RAW) -> dict[tuple[str, str], dict[int, Point]]:
    """Series by (country, chapter) from the stored answers: year -> Point. Refused chapters are absent."""
    series: dict[tuple[str, str], dict[int, Point]] = {}
    for all_path in sorted((raw / "chapters").glob("*/*/all.json")):
        iso3, year = all_path.parts[-3], int(all_path.parts[-2])
        total_answer = json.loads(all_path.read_text())["result"]
        total = float(total_answer["total"])
        icd_list = total_answer["cause"]["icd_list"]
        for path in sorted(all_path.parent.glob("*.json")):
            if path.name == "all.json":
                continue
            answer = json.loads(path.read_text())
            chapter = answer["arguments"]["cause"]
            point = Point(iso3, year, icd_list, chapter, float(answer["result"]["total"]), total)
            series.setdefault((iso3, chapter), {})[year] = point
    return series


def _noise(a: Point, b: Point) -> float:
    """Standard error of the difference between two shares."""
    p = (a.share + b.share) / 2
    return math.sqrt(p * (1 - p) * (1 / a.total + 1 / b.total)) if a.total and b.total else math.inf


def is_step(a: Point, b: Point) -> bool:
    change = b.share - a.share
    relative = a.share == 0 or abs(change) >= STEP_RELATIVE * a.share
    return abs(change) >= STEP_MIN and relative and abs(change) > SE_MULTIPLE * _noise(a, b)


def is_drift(a: Point, b: Point) -> bool:
    change = b.share - a.share
    ratio = math.inf if a.share == 0 else b.share / a.share
    return (
        abs(change) >= DRIFT_MIN
        and (ratio >= DRIFT_RATIO or ratio <= 1 / DRIFT_RATIO)
        and abs(change) > SE_MULTIPLE * _noise(a, b)
    )


def labels(a: Point, b: Point) -> list[str]:
    out = []
    if b.chapter == "U00-U99" and b.year in COVID_YEARS:
        out.append("expected: COVID-19")
    if a.icd_list != b.icd_list:
        out.append(f"cause list changed ({a.icd_list} to {b.icd_list})")
    return out


def flags(series: dict[tuple[str, str], dict[int, Point]]) -> list[dict[str, object]]:
    """Every step (consecutive years) and drift (five years apart) of METHOD.md."""
    out: list[dict[str, object]] = []
    for (_, _), points in sorted(series.items()):
        for year, b in sorted(points.items()):
            for kind, gap, test in (("step", 1, is_step), ("drift", 5, is_drift)):
                a = points.get(year - gap)
                if a is None or not test(a, b):
                    continue
                out.append(
                    {
                        "iso3": b.iso3,
                        "chapter": b.chapter,
                        "kind": kind,
                        "from_year": a.year,
                        "to_year": b.year,
                        "from_share": round(a.share, 5),
                        "to_share": round(b.share, 5),
                        "change_points": round((b.share - a.share) * 100, 2),
                        "from_deaths": int(a.deaths),
                        "to_deaths": int(b.deaths),
                        "from_total": int(a.total),
                        "to_total": int(b.total),
                        "from_list": a.icd_list,
                        "to_list": b.icd_list,
                        "labels": "; ".join(labels(a, b)),
                    }
                )
    return out
