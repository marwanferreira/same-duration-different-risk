"""Regenerate the risk lab reports, interactive review, and figures."""

import argparse
from importlib.util import find_spec
from pathlib import Path

from .backtest import calendar_sessions, evaluate, write_backtest
from .basis import load_basis
from .basis_review import write_basis_review
from .experiment import run_experiment, write_report
from .market_data import HISTORY, RECENT_CURVES, load_curves
from .review import write_review
from .validation import replay, summarize, write_replay


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build"))
    parser.add_argument("--plots", action="store_true", help="Render PNG figures using Matplotlib")
    args = parser.parse_args()
    if args.plots and find_spec("matplotlib") is None:
        parser.error("--plots requires Matplotlib. Install with: python -m pip install '.[plots]'")

    historical = load_curves(HISTORY)
    history = historical | load_curves(RECENT_CURVES)
    sessions = calendar_sessions(history)
    marks = replay(sessions)
    panels = summarize(marks)
    experiment = run_experiment()
    var_results = evaluate(historical)
    write_report(experiment, args.output)
    write_backtest(var_results, args.output)
    write_replay(marks, panels, args.output)
    write_review(sessions, panels, args.output)
    basis = write_basis_review(load_basis(history), args.output)

    if args.plots:
        from .backtest_chart import render as plot_var
        from .basis_chart import render as plot_basis
        from .chart import render as plot_experiment
        from .validation_chart import render as plot_validation, render_costs

        plot_experiment(args.output / "curve-twist.png", experiment)
        plot_var(args.output / "var-backtest.png", var_results)
        plot_validation(panels, args.output / "hedge-validation.png")
        render_costs(panels, args.output / "hedge-costs.png")
        plot_basis(basis, args.output / "sovereign-basis.png")

    print(f"Wrote the risk lab to {args.output.resolve()}")


if __name__ == "__main__":
    main()
