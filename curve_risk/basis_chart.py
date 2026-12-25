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
SCALED = "#b58a1b"


def render(payload: dict, output: Path) -> None:
    fig = plt.figure(figsize=(12, 7.6), facecolor=BACKGROUND)
    grid = fig.add_gridspec(2, 2, height_ratios=(1, 0.72))
    history = fig.add_subplot(grid[0, 0])
    exceptions = fig.add_subplot(grid[0, 1])
    timing = fig.add_subplot(grid[1, :])
    fig.subplots_adjust(left=0.085, right=0.95, top=0.79, bottom=0.16, hspace=0.95, wspace=0.30)
    fig.text(0.07, 0.935, "Beyond the benchmark hedge", fontsize=23, weight="bold", color=INK)
    fig.text(
        0.07, 0.882, "ECB all-ratings sovereign curve versus the AAA curve",
        fontsize=11, color=MUTED,
    )
    for axis in (history, exceptions, timing):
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
    for model, label, color, offset in (
        ("Benchmark only", "Benchmark only", PROXY, -0.27),
        ("Benchmark + basis", "Benchmark + basis", BASIS, 0.0),
        ("Benchmark + basis, volatility-scaled", "Volatility-scaled", SCALED, 0.27),
    ):
        sample = [row for row in payload["validation"] if row["model"] == model]
        rates = [row["exceptions"] / row["sessions"] for row in sample]
        positions = [index + offset for index in range(len(rates))]
        exceptions.bar(positions, rates, width=0.25, color=color, label=label)
        for x, rate in zip(positions, rates):
            exceptions.text(x, rate + 0.012, f"{rate:.1%}", ha="center", color=INK, fontsize=7.2)
    exceptions.axhline(0.025, color=MUTED, linewidth=0.85, linestyle="--", label="Nominal 2.5%")
    exceptions.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2,
                      frameon=False, labelcolor=INK, fontsize=7.1)
    forward_dates, losses, forecasts, scaled = zip(*payload["follow_up"])
    window = payload["window"]
    timing.set_title("Joint VaR misses cluster in 2026", loc="left", fontsize=12, weight="bold", color=INK)
    timing.set_ylabel("Daily loss and VaR (€k)", color=MUTED, fontsize=9)
    timing.set_ylim(0, max(*losses, *forecasts, *scaled) / 1_000 * 1.14)
    timing.axvspan(
        date.fromisoformat(window["first"]), date.fromisoformat(window["last"]),
        color="#f2ded1", alpha=0.85, label=f'{window["exceptions"]} exceptions in {window["sessions"]} sessions',
    )
    timing.vlines(forward_dates, 0, [max(0, loss) / 1_000 for loss in losses],
                  color="#a9b7bd", linewidth=0.65, label="Realized loss")
    timing.plot(forward_dates, [var / 1_000 for var in forecasts],
                color=BASIS, linewidth=1.45, label="Joint 97.5% VaR")
    timing.plot(forward_dates, [var / 1_000 for var in scaled],
                color=SCALED, linewidth=1.1, linestyle="--", label="Volatility-scaled VaR")
    misses = [(day, loss / 1_000) for day, loss, var in zip(forward_dates, losses, forecasts) if loss > var]
    timing.scatter([day for day, _ in misses], [loss for _, loss in misses],
                   color=PROXY, s=13, zorder=3, label="Joint VaR exception")
    timing.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    timing.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    timing.legend(loc="upper center", bbox_to_anchor=(0.5, -0.19), ncol=5,
                  frameon=False, labelcolor=INK, fontsize=7.5)
    fig.text(0.95, 0.028, "Source: ECB statistics and next-session model validation",
             ha="right", fontsize=8, color=MUTED)
    fig.savefig(output, dpi=160, facecolor=BACKGROUND)
    plt.close(fig)
