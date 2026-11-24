"""Render the README figure using the experiment's calculated values."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from .experiment import Experiment, run_experiment
from .risk import KEY_TENORS, key_rate_dv01

COLORS = ("#176d92", "#a54124")
BACKGROUND = "#f7f8fa"
INK = "#172b3b"
MUTED = "#506273"


def render(output: Path, experiment: Experiment | None = None) -> None:
    if experiment is None:
        experiment = run_experiment()
    fig, (exposure, stress) = plt.subplots(1, 2, figsize=(12, 5.1), facecolor=BACKGROUND)
    fig.subplots_adjust(left=0.09, right=0.96, top=0.69, bottom=0.18, wspace=0.52)
    fig.text(0.07, 0.92, "Same duration, different risk", fontsize=23, weight="bold", color=INK)
    fig.text(
        0.07, 0.845, "Two €100m euro bond portfolios with equal parallel DV01 and the same 5Y hedge",
        fontsize=11, color=MUTED,
    )
    for axis in (exposure, stress):
        axis.set_facecolor(BACKGROUND)
        axis.set_axisbelow(True)
        axis.spines[:].set_visible(False)
        axis.tick_params(length=0, colors=MUTED, labelsize=9)

    exposure.set_title("Where the rate sensitivity sits", loc="left", color=INK, fontsize=13, weight="bold", pad=11)
    exposure.set_ylabel("Key-rate DV01 (€k per bp)", color=MUTED, fontsize=9)
    exposure.set_xticks(range(len(KEY_TENORS)), [f"{year}Y" for year in KEY_TENORS])
    exposure.set_ylim(0, 51)
    exposure.grid(axis="y", color="#d9e0e7", linewidth=0.75)

    scenarios = ("Parallel +50 bp", "Steepener", "Flattener", "ECB curve replay")
    stress.set_title("What the hedge leaves behind", loc="left", color=INK, fontsize=13, weight="bold", pad=11)
    stress.set_xlabel("Full-revaluation P&L after hedge (€m)", color=MUTED, fontsize=9)
    stress.set_yticks(range(len(scenarios)), scenarios)
    stress.invert_yaxis()
    stress.set_xlim(-2.25, 0.85)
    stress.set_xticks([-2.0, -1.0, 0.0, 0.5])
    stress.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    stress.grid(axis="x", color="#d9e0e7", linewidth=0.75)
    stress.axvline(0, color=MUTED, linewidth=0.9)

    for portfolio, color, offset in zip(experiment.portfolios, COLORS, (-0.17, 0.17)):
        exposure.bar(
            [index + offset for index in range(len(KEY_TENORS))],
            [value / 1_000 for value in key_rate_dv01(portfolio, experiment.curve)],
            width=0.29, label=portfolio.name, color=color,
        )
        results = [row for row in experiment.results if row.portfolio == portfolio.name]
        stress.barh(
            [index + offset for index in range(len(results))],
            [row.hedged_eur / 1_000_000 for row in results], height=0.28, color=color,
        )

    steepener = next(row for row in experiment.results if row.scenario == "Steepener" and row.portfolio == "Barbell")
    stress.text(
        steepener.hedged_eur / 1_000_000 + 0.10, 1.17,
        f"−€{abs(steepener.hedged_eur) / 1_000_000:.2f}m",
        color="white", weight="bold", fontsize=9, va="center",
    )
    handles, labels = exposure.get_legend_handles_labels()
    fig.legend(
        handles, labels, loc="lower left", bbox_to_anchor=(0.07, 0.02), frameon=False,
        ncol=2, labelcolor=INK, fontsize=10,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.text(0.96, 0.04, "Source: ECB statistics and scenario calculations",
             ha="right", fontsize=8, color=MUTED)
    fig.savefig(output, dpi=160, facecolor=BACKGROUND)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build/curve_risk.png"))
    render(parser.parse_args().output)
