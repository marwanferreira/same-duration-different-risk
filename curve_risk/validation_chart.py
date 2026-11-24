"""Plot the daily hedge comparison and paired expected-shortfall intervals."""

from pathlib import Path

import matplotlib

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
