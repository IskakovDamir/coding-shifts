"""Small multiples of every country-chapter series with an unlabelled flag (REPORT.md).

Usage: uv run python scripts/figures.py   (needs the "figures" extra)

Each panel shows the chapter's share of registered deaths over the ICD-10 years from data/derived/chapter_shares.csv,
with the years that end a flagged step or drift marked. One series per panel, so the panel title names it.
"""

from __future__ import annotations

import csv
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from shifts.server import ROOT

DERIVED = ROOT / "data" / "derived"
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
LINE, MARK = "#2a78d6", "#eb6834"


def main() -> None:
    flags = [f for f in csv.DictReader((DERIVED / "flags.csv").open()) if not f["labels"]]
    shares = defaultdict(dict)
    for r in csv.DictReader((DERIVED / "chapter_shares.csv").open()):
        shares[(r["iso3"], r["chapter"])][int(r["year"])] = float(r["share"])
    marked = defaultdict(set)
    for f in flags:
        marked[(f["iso3"], f["chapter"])].add(int(f["to_year"]))
    keys = sorted(marked)
    cols = 4
    rows = (len(keys) + cols - 1) // cols
    plt.rcParams.update({"font.size": 8, "axes.edgecolor": AXIS, "axes.linewidth": 0.6, "xtick.color": MUTED,
                         "ytick.color": MUTED, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2})  # fmt: skip
    fig, axes = plt.subplots(rows, cols, figsize=(11, 2.0 * rows), layout="constrained", facecolor=SURFACE)
    for ax, key in zip(axes.flat, keys, strict=False):
        years = sorted(shares[key])
        ax.set_facecolor(SURFACE)
        ax.grid(color=GRID, linewidth=0.5)
        ax.spines[["top", "right"]].set_visible(False)
        runs, run = [], [years[0]]
        for y in years[1:]:
            if y == run[-1] + 1:
                run.append(y)
            else:
                runs.append(run)
                run = [y]
        runs.append(run)
        for r in runs:
            ax.plot(r, [shares[key][y] * 100 for y in r], color=LINE, lw=1.6)
        flagged = sorted(marked[key])
        ax.scatter(flagged, [shares[key][y] * 100 for y in flagged], color=MARK, s=22, zorder=3,
                   edgecolors=SURFACE, linewidths=1)  # fmt: skip
        ax.set_title(f"{key[0]}, {key[1]}", fontsize=8.5, loc="left", color=INK, fontweight="bold")
        ax.set_ylim(bottom=0)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True, nbins=5))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    for ax in list(axes.flat)[len(keys) :]:
        ax.set_visible(False)
    fig.suptitle("Share of registered deaths in the chapter, ICD-10 years; orange marks the end year of a flagged "
                 "step or drift", x=0.01, ha="left", fontsize=10, fontweight="bold", color=INK)  # fmt: skip
    fig.supxlabel("Source tables: data/derived/chapter_shares.csv and data/derived/flags.csv", x=0.01, ha="left",
                  fontsize=7, color=MUTED)  # fmt: skip
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "unlabelled_series.png", dpi=170)
    print(f"{len(keys)} panels")


if __name__ == "__main__":
    main()
