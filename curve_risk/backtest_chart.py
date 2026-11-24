"""Plot hedge capital usage and VaR timing from the walk-forward study."""

import argparse
from pathlib import Path
from statistics import median, stdev

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from .backtest import HISTORY, WINDOWS, Observation, evaluate
from .chart import BACKGROUND, INK, MUTED
from .market_data import load_curves

HISTORICAL = "#a54124"
EWMA = "#176d92"
STRATEGY_COLORS = ("#506273", "#a54124", "#81641c", "#176d92")


def render(output: Path, rows: list[Observation] | None = None) -> None:
    if rows is None:
        rows = evaluate(load_curves(HISTORY))
    fig, (tradeoff, tail) = plt.subplots(1, 2, figsize=(12, 5.25), facecolor=BACKGROUND)
    fig.subplots_adjust(left=0.085, right=0.96, top=0.72, bottom=0.20, wspace=0.32)
    sessions = len({row.realized_on for row in rows})
    fig.text(0.07, 0.92, "How much hedge is enough?", fontsize=22, weight="bold", color=INK)
    fig.text(
        0.07, 0.85, f"{sessions:,} out-of-sample sessions on the ECB euro AAA spot curve",
        fontsize=11, color=MUTED,
    )
    for axis in (tradeoff, tail):
        axis.set_facecolor(BACKGROUND)
        axis.set_axisbelow(True)
        axis.spines[:].set_visible(False)
        axis.grid(axis="y", color="#d9e0e7", linewidth=0.8)
        axis.tick_params(length=0, colors=MUTED, labelsize=9)

    tradeoff.set_title("Lower volatility takes more gross exposure", loc="left", fontsize=11, color=INK, weight="bold")
    tradeoff.set_xlabel("Median gross hedge market value / NAV (%)", fontsize=9, color=MUTED)
    tradeoff.set_ylabel("Daily P&L volatility (€k)", fontsize=9, color=MUTED)
    tradeoff.set_xlim(-15, 230)
    tradeoff.set_ylim(0, 255)
    tradeoff.set_xticks([0, 50, 100, 150, 200])
    strategies = tuple(dict.fromkeys(row.strategy for row in rows))
    for strategy, color in zip(strategies, STRATEGY_COLORS):
        sample = [row for row in rows if row.strategy == strategy]
        gross = 100 * median(row.gross_hedge_nav_ratio for row in sample)
        vol = stdev(row.pnl_eur for row in sample) / 1_000
        tradeoff.scatter(gross, vol, s=52, color=color)
        offset = -7 if strategy in {"125% gross cap", "Key-rate hedge"} else 7
        tradeoff.annotate(
            f"{strategy}\n€{vol:.1f}k", (gross, vol), xytext=(offset, 9),
            textcoords="offset points", fontsize=8, color=color,
            ha="right" if offset < 0 else "left",
        )

    start, end = WINDOWS["2022 rates sell-off"]
    sample = [row for row in rows if row.strategy == "Key-rate hedge" and start <= row.realized_on <= end]
    dates = [row.realized_on for row in sample]
    losses = [-row.pnl_eur / 1_000 for row in sample]
    tail.set_title("2022 VaR on the key-rate hedge", loc="left", fontsize=11, color=INK, weight="bold")
    tail.set_ylabel("Daily loss and 97.5% VaR (€k)", fontsize=9, color=MUTED)
    tail.axhline(0, color=MUTED, linewidth=0.7)
    tail.vlines(dates, 0, losses, color="#a0adbb", linewidth=0.65, label="Realized loss")
    tail.plot(dates, [row.historical_var_eur / 1_000 for row in sample],
              color=HISTORICAL, linewidth=1.6, label="Historical")
    tail.plot(dates, [row.ewma_var_eur / 1_000 for row in sample],
              color=EWMA, linewidth=1.6, label="Gaussian EWMA")
    tail.set_xlim(start, end)
    tail.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
    tail.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    tail.legend(loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=3,
                frameon=False, labelcolor=INK, fontsize=7.5)
    fig.text(
        0.96, 0.025, "Source: ECB statistics and walk-forward calculations",
        ha="right", fontsize=8, color=MUTED,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, facecolor=BACKGROUND)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build/hedge_backtest.png"))
    render(parser.parse_args().output)
