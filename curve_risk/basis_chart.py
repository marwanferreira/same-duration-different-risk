"""Visualize the ECB basis history and forecast exceptions by model."""

from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

from .chart import BACKGROUND, INK, MUTED

RATE = "#176d92"
BASIS = "#116856"
PROXY = "#a54124"


def render(payload: dict, output: Path) -> None:
    fig, (history, exceptions) = plt.subplots(1, 2, figsize=(12, 5.05), facecolor=BACKGROUND)
    fig.subplots_adjust(left=0.085, right=0.95, top=0.71, bottom=0.19, wspace=0.30)
    fig.text(0.07, 0.92, "Beyond the benchmark hedge", fontsize=23, weight="bold", color=INK)
    fig.text(
        0.07, 0.845, "ECB all-ratings sovereign curve versus the AAA curve",
        fontsize=11, color=MUTED,
    )
    for axis in (history, exceptions):
        axis.set_facecolor(BACKGROUND)
        axis.set_axisbelow(True)
        axis.spines[:].set_visible(False)
        axis.tick_params(length=0, colors=MUTED, labelsize=9)
        axis.grid(axis="y", color="#d9e0e7", linewidth=0.75)

    timeline = [date.fromisoformat(row[0]) for row in payload["history"]]
    for column, color, label in ((1, RATE, "2Y basis"), (2, BASIS, "10Y basis")):
        history.plot(timeline, [point[column] for point in payload["history"]], color=color,
                     linewidth=1.15, label=label)
    for case in payload["cases"]:
        history.axvline(date.fromisoformat(case["realized_on"]), color=MUTED,
                        linewidth=0.65, linestyle=":")
    history.set_title("The yield gap moves across maturities", loc="left", fontsize=12, weight="bold", color=INK)
    history.set_ylabel("All-ratings minus AAA spot yield (bp)", color=MUTED, fontsize=9)
    history.xaxis.set_major_locator(mdates.YearLocator(2))
    history.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    history.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2,
                   frameon=False, labelcolor=INK, fontsize=8)

    periods = tuple(dict.fromkeys(row["period"] for row in payload["validation"]))
    exceptions.set_title("A rate-only VaR misses the basis", loc="left", fontsize=12, weight="bold", color=INK)
    exceptions.set_ylabel("Realized exception rate", color=MUTED, fontsize=9)
    exceptions.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    exceptions.set_ylim(0, 0.67)
    exceptions.set_xticks(range(len(periods)), periods)
    for model, color, offset in (("Benchmark only", PROXY, -0.18), ("Benchmark + basis", BASIS, 0.18)):
        sample = [row for row in payload["validation"] if row["model"] == model]
        rates = [row["exceptions"] / row["sessions"] for row in sample]
        positions = [index + offset for index in range(len(rates))]
        exceptions.bar(positions, rates, width=0.31, color=color, label=model)
        for x, rate in zip(positions, rates):
            exceptions.text(x, rate + 0.012, f"{rate:.1%}", ha="center", color=INK, fontsize=8)
    exceptions.axhline(0.025, color=MUTED, linewidth=0.85, linestyle="--", label="Nominal 2.5%")
    exceptions.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3,
                      frameon=False, labelcolor=INK, fontsize=7.1)
    fig.text(0.95, 0.028, "Source: ECB statistics and next-session model validation",
             ha="right", fontsize=8, color=MUTED)
    fig.savefig(output, dpi=160, facecolor=BACKGROUND)
    plt.close(fig)
