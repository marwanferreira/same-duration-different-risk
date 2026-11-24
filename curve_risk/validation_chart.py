"""Plot the daily hedge comparison and paired expected-shortfall intervals."""

from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from .chart import BACKGROUND, INK, MUTED

PERIOD_COLORS = ("#176d92", "#3c806b")


def render(panels: list[dict], output: Path) -> None:
    fig, (levels, changes) = plt.subplots(1, 2, figsize=(12, 5.1), facecolor=BACKGROUND)
    fig.subplots_adjust(left=0.20, right=0.96, top=0.72, bottom=0.23, wspace=0.60)
    fig.text(0.06, 0.92, "Hedge availability matters", fontsize=23, weight="bold", color=INK)
    fig.text(
        0.06, 0.845, "Daily repricing at a 125% gross cap and zero parallel DV01",
        fontsize=11, color=MUTED,
    )
    for axis in (levels, changes):
        axis.set_facecolor(BACKGROUND)
        axis.set_axisbelow(True)
        axis.spines[:].set_visible(False)
        axis.grid(axis="x", color="#d9e0e7", linewidth=0.75)
        axis.tick_params(length=0, colors=MUTED, labelsize=9)
        axis.invert_yaxis()

    levels.set_title("Realized tail loss", loc="left", color=INK, fontsize=13, weight="bold")
    levels.set_xlabel("97.5% expected shortfall (€k)", fontsize=9, color=MUTED)
    levels.set_yticks(range(4), ["Capped blend", "Optimized 8Y proxy", "10Y capped at 20%", "10Y available"])
    levels.set_xlim(0, 53)

    changes.set_title("Change versus the capped blend", loc="left", color=INK, fontsize=13, weight="bold")
    changes.set_xlabel("Expected shortfall change (€k)", fontsize=9, color=MUTED)
    changes.set_yticks(range(3), ["8Y proxy", "Limited 10Y", "10Y available"])
    changes.set_xlim(-59, 10)
    changes.axvline(0, color=MUTED, linewidth=0.9)

    for panel, color, offset in zip(panels, PERIOD_COLORS, (-0.16, 0.16)):
        rows = panel["rows"]
        name = f'{panel["label"]} ({rows[0]["sessions"]:,} sessions)'
        values = [row["tail_loss"] / 1_000 for row in rows]
        levels.barh([index + offset for index in range(len(rows))], values,
                    height=0.26, label=name, color=color)
        for index, value in enumerate(values):
            levels.text(value + 0.7, index + offset, f"{value:.1f}",
                        va="center", fontsize=7.5, color=INK)

        for index, row in enumerate(rows[1:]):
            relative = (row["tail_loss"] - rows[0]["tail_loss"]) / 1_000
            low, high = (value / 1_000 for value in row["delta_interval"])
            changes.hlines(index + offset, low, high, color=color, linewidth=1.4)
            changes.plot(relative, index + offset, "o", color=color, markersize=4.5)

    handles, labels = levels.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower left", bbox_to_anchor=(0.06, 0.05),
               ncol=2, frameon=False, labelcolor=INK, fontsize=9)
    fig.text(
        0.96, 0.073, "95% paired block-bootstrap intervals",
        ha="right", color=MUTED, fontsize=8,
    )
    fig.text(0.96, 0.027, "Source: ECB statistics and daily hedge replay", ha="right", color=MUTED, fontsize=8)
    fig.savefig(output, dpi=160, facecolor=BACKGROUND)
    plt.close(fig)


def render_costs(panels: list[dict], output: Path) -> None:
    fig, axes = plt.subplots(1, len(panels), sharey=True, figsize=(12, 4.5), facecolor=BACKGROUND)
    fig.subplots_adjust(left=0.095, right=0.94, top=0.69, bottom=0.23, wspace=0.2)
    fig.text(0.07, 0.92, "Stress-testing the hedge with trading costs",
             fontsize=21, weight="bold", color=INK)
    fig.text(0.07, 0.835, "Net tail loss versus the simple capped blend at the same assumed cost",
             fontsize=11, color=MUTED)
    for axis, panel in zip(np.atleast_1d(axes), panels):
        axis.set_facecolor(BACKGROUND)
        axis.set_axisbelow(True)
        axis.spines[:].set_visible(False)
        axis.grid(axis="y", color="#d9e0e7", linewidth=0.75)
        axis.tick_params(length=0, colors=MUTED, labelsize=9)
        axis.set_title(panel["label"], loc="left", fontsize=12, color=INK, weight="bold")
        axis.set_xlabel("Assumed cost per euro of hedge traded (bp)", color=MUTED, fontsize=9)
        axis.axhline(0, color=MUTED, linewidth=0.9)
        baseline = panel["rows"][0]["cost_levels"]
        costs = [level["cost_bp"] for level in baseline]
        axis.set_xticks(costs)
        for row, color in zip(panel["rows"][1:3], ("#a54124", "#116856")):
            difference = [
                (level["tail_loss"] - control["tail_loss"]) / 1_000
                for level, control in zip(row["cost_levels"], baseline)
            ]
            axis.plot(costs, difference, color=color, marker="o", linewidth=1.6,
                      markersize=4, label=row["strategy"])
    axes = np.atleast_1d(axes)
    axes[0].set_ylabel("Change in net 97.5% ES (€k)", color=MUTED, fontsize=9)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower left", bbox_to_anchor=(0.065, 0.035),
               ncol=2, frameon=False, labelcolor=INK, fontsize=9)
    fig.text(0.94, 0.052, "Source: ECB statistics and hedge-turnover stress",
             ha="right", fontsize=8, color=MUTED)
    fig.savefig(output, dpi=160, facecolor=BACKGROUND)
    plt.close(fig)
