"""Small multiples of every country-chapter series with a flag outside the COVID-19 label (REPORT.md).

Usage: uv run python scripts/figures.py   (needs the "figures" extra)

Each panel shows the chapter's share of registered deaths over the scanned years, from
data/derived/chapter_shares.csv. A filled circle marks the end year of a flagged step and an open diamond the end year
of a flagged drift, from data/derived/flags.csv. A dotted vertical line marks a year whose cause list differs from the
list of the year reported before it. One series per panel, so the panel title names it.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from itertools import pairwise

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from shifts.names import CHAPTER_NAMES, COUNTRY_NAMES
from shifts.server import ROOT

DERIVED = ROOT / "data" / "derived"
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
LINE, MARK = "#2a78d6", "#eb6834"
STEP = {"marker": "o", "s": 34, "color": MARK, "edgecolors": SURFACE, "linewidths": 1.2, "zorder": 4}
DRIFT = {"marker": "D", "s": 52, "facecolors": "none", "edgecolors": MARK, "linewidths": 1.3, "zorder": 3}
COLUMNS = 4


def main() -> None:
    marked = {"step": defaultdict(set), "drift": defaultdict(set)}
    for f in csv.DictReader((DERIVED / "flags.csv").open()):
        if "COVID-19" not in f["labels"]:
            marked[f["kind"]][(f["iso3"], f["chapter"])].add(int(f["to_year"]))
    shares, lists = defaultdict(dict), defaultdict(dict)
    for r in csv.DictReader((DERIVED / "chapter_shares.csv").open()):
        shares[(r["iso3"], r["chapter"])][int(r["year"])] = int(r["deaths"]) / int(r["all_deaths"]) * 100
        lists[r["iso3"]][int(r["year"])] = r["icd_list"]
    keys = sorted(set(marked["step"]) | set(marked["drift"]), key=lambda k: (COUNTRY_NAMES[k[0]], k[1]))
    rows = -(-len(keys) // COLUMNS)
    plt.rcParams.update({"font.size": 8, "axes.edgecolor": AXIS, "axes.linewidth": 0.6, "xtick.color": MUTED,
                         "ytick.color": MUTED, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2})  # fmt: skip
    fig, axes = plt.subplots(rows, COLUMNS, figsize=(11, 2.15 * rows), layout="constrained", facecolor=SURFACE)
    for ax, key in zip(axes.flat, keys, strict=False):
        series = shares[key]
        years = sorted(series)
        ax.set_facecolor(SURFACE)
        ax.grid(color=GRID, linewidth=0.5)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        runs = [[years[0]]]
        for year in years[1:]:
            if year == runs[-1][-1] + 1:
                runs[-1].append(year)
            else:
                runs.append([year])
        for run in runs:  # a gap in the reported years breaks the line
            ax.plot(run, [series[y] for y in run], color=LINE, lw=1.6, marker="o", ms=2.2)
        for before, year in pairwise(years):
            if lists[key[0]][before] != lists[key[0]][year]:
                ax.axvline(year, color=MUTED, lw=0.9, ls=(0, (1, 2)), zorder=1)
        for kind, style in (("drift", DRIFT), ("step", STEP)):
            flagged = sorted(marked[kind][key])
            ax.scatter(flagged, [series[y] for y in flagged], **style)
        ax.set_title(COUNTRY_NAMES[key[0]], fontsize=8.5, loc="left", color=INK, fontweight="bold", pad=15)
        ax.annotate(f"{key[1]} {CHAPTER_NAMES[key[1]]}", xy=(0, 1), xycoords="axes fraction", xytext=(0, 4),
                    textcoords="offset points", fontsize=7.5, color=INK2)  # fmt: skip
        ax.set_ylim(0, max(series.values()) * 1.12)
        ax.set_xlim(years[0] - 0.7, years[-1] + 0.7)
        ticks = [y for y in range(years[0], years[-1] + 1) if y % 5 == 0]
        ax.set_xticks(ticks if len(ticks) > 1 else [years[0], years[-1]])
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=4))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}%"))
    for ax in list(axes.flat)[len(keys) :]:
        ax.set_visible(False)
    drift = {"ls": "", "marker": "D", "ms": 6.5, "markerfacecolor": "none", "markeredgecolor": MARK}
    handles = [
        Line2D([], [], color=LINE, lw=1.6, marker="o", ms=2.2, label="the chapter's share of registered deaths"),
        Line2D(
            [], [], ls="", marker="o", ms=6, color=MARK, markeredgecolor=SURFACE, label="end year of a flagged step"
        ),
        Line2D([], [], **drift, markeredgewidth=1.3, label="end year of a flagged drift"),
        Line2D([], [], color=MUTED, lw=0.9, ls=(0, (1, 2)), label="first year under another cause list"),
    ]
    fig.legend(handles=handles, loc="outside upper left", ncols=4, frameon=False, fontsize=8.5, labelcolor=INK)
    fig.supxlabel("Source tables: data/derived/chapter_shares.csv and data/derived/flags.csv", x=0.01, ha="left",
                  fontsize=7, color=MUTED)  # fmt: skip
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "flagged_series.png", dpi=170)
    print(f"{len(keys)} panels")


if __name__ == "__main__":
    main()
