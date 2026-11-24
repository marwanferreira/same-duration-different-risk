"""Build an offline risk review and a daily validation of hedge repairs."""

import argparse
import json
from datetime import date
from pathlib import Path

from .backtest import (
    CONFIDENCE,
    Session,
    calendar_sessions,
    discount_changes,
    discounted_cashflows,
    historical_tail,
    shock_pnl,
)
from .experiment import STARTING_NAV, euro
from .hedges import GROSS_CAP, gross_hedge_value, hedge_policies
from .market_data import HISTORY, RECENT_CURVES, TENORS, load_curves
from .planning import HEDGE_SETS, MENU_LABELS, optimize_hedge
from .risk import BP, KEY_TENORS, Portfolio, matched_portfolios
from .validation import replay, summarize, write_replay

CAPS = (1.10, GROSS_CAP, 1.50, 2.00)
CASES = {
    date(2026, 9, 14): "A recent VaR exception",
    date(2022, 8, 30): "When the key-rate hedge missed",
    date(2022, 11, 11): "When the 125% cap mattered",
    date(2020, 3, 20): "When the curve shifted unevenly",
}
LOSS_LIMIT = 50_000
TEMPLATE = Path(__file__).with_name("review_template.html")


def review_curves(session: Session) -> tuple[list[float], list[float]]:
    base, realized = session.base, session.realized
    observed = [(right - left) / BP for left, right in zip(base.rates, realized.rates)]
    reconstructed = base.shift(KEY_TENORS, tuple(observed[year - 1] for year in KEY_TENORS))
    fitted = [(right - left) / BP for left, right in zip(base.rates, reconstructed.rates)]
    return observed, fitted


def case_review(session: Session, snapshot_date: date) -> dict:
    result = {
        "title": CASES[session.realized_on],
        "as_of": session.as_of.isoformat(),
        "realized_on": session.realized_on.isoformat(),
        "snapshot_date": snapshot_date.isoformat(),
        "loss_limit": LOSS_LIMIT,
    }
    if snapshot_date != session.as_of:
        return result | {"status": "withheld"}

    _, barbell = matched_portfolios(session.base, STARTING_NAV)
    policies = hedge_policies(barbell, session.base)
    incumbent_name = "125% gross cap" if session.realized_on == date(2022, 11, 11) else "Key-rate hedge"
    incumbent_legs = policies[incumbent_name]
    incumbent = Portfolio(incumbent_name, (*barbell.positions, *incumbent_legs))
    pvs = discounted_cashflows(incumbent, session.base)
    observed, fitted = review_curves(session)
    reconstructed = session.base.shift(TENORS, tuple(fitted))
    replay = discount_changes(session.base, session.realized)
    incumbent_pnl = shock_pnl(pvs, replay)
    fitted_pnl = shock_pnl(pvs, discount_changes(session.base, reconstructed))
    incumbent_var, incumbent_es = historical_tail(
        [-shock_pnl(pvs, move) for move in session.prior_shocks], CONFIDENCE
    )

    alternatives = {}
    current_values = {leg.bond: leg.value(session.base) for leg in incumbent_legs}
    for menu, (instruments, leg_caps) in HEDGE_SETS.items():
        options = []
        for cap in CAPS:
            plan = optimize_hedge(barbell, session.base, session.prior_shocks, instruments, cap, leg_caps)
            repaired = Portfolio("Tail-risk hedge", (*barbell.positions, *plan.legs))
            values = {leg.bond: leg.value(session.base) for leg in plan.legs}
            bonds = sorted(values.keys() | current_values.keys(), key=lambda bond: bond.maturity)
            options.append({
                "cap": cap,
                "gross": gross_hedge_value(plan.legs, session.base) / STARTING_NAV,
                "es": plan.expected_shortfall,
                "next_pnl": repaired.pv_change(session.base, session.realized),
                "trades": [
                    {"tenor": bond.maturity, "change": values.get(bond, 0) - current_values.get(bond, 0)}
                    for bond in bonds
                ],
            })
        alternatives[menu] = options

    status = "within_limit"
    if -incumbent_pnl > LOSS_LIMIT:
        status = "breach"
    elif -incumbent_pnl > incumbent_var:
        status = "var_exception"
    return result | {
        "status": status,
        "incumbent": incumbent_name,
        "incumbent_pnl": incumbent_pnl,
        "incumbent_fit_pnl": fitted_pnl,
        "incumbent_var": incumbent_var,
        "incumbent_es": incumbent_es,
        "incumbent_gross": gross_hedge_value(incumbent_legs, session.base) / STARTING_NAV,
        "observed": observed,
        "fitted": fitted,
        "alternatives": alternatives,
    }


def write_review(
    sessions: list[Session], panels: list[dict], output: Path
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    keyed = {session.realized_on: session for session in sessions}
    cases = [case_review(keyed[day], keyed[day].as_of) for day in CASES]
    lead_date = next(iter(CASES))
    lead_index = next(index for index, session in enumerate(sessions) if session.realized_on == lead_date)
    lead = sessions[lead_index]
    stale_case = case_review(lead, sessions[lead_index - 1].as_of)
    stale_case["title"] = "Stale snapshot drill"

    payload = {"cases": [*cases, stale_case], "validation": panels, "menus": MENU_LABELS}
    encoded = json.dumps(payload, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    html = TEMPLATE.read_text(encoding="utf-8").replace("__REVIEW_DATA__", encoded)
    (output / "risk_review.html").write_text(html, encoding="utf-8")

    lines = [
        "# Hedge repair review", "",
        "Historical scenario ES minimized under zero parallel DV01. All alternatives in this table use a 125% gross cap.",
        "All portfolios and limits are illustrative. Source: ECB statistics.", "",
        "| Realized session | Incumbent | Incumbent P&L | Historical VaR | P&L between nodes | Proxy ES | Limited 10Y ES | Unrestricted 10Y ES |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for case in cases:
        proxy, limited, direct = (case["alternatives"][menu][CAPS.index(GROSS_CAP)] for menu in HEDGE_SETS)
        lines.append(
            f'| {case["realized_on"]} | {case["incumbent"]} | {euro(case["incumbent_pnl"])} | '
            f'{euro(case["incumbent_var"])} | {euro(case["incumbent_pnl"] - case["incumbent_fit_pnl"])} | '
            f'{euro(proxy["es"])} | {euro(limited["es"])} | {euro(direct["es"])} |'
        )
    lines.append("")
    (output / "hedge_repair.md").write_text("\n".join(lines), encoding="utf-8")


def generate(output: Path) -> None:
    curves = load_curves(HISTORY) | load_curves(RECENT_CURVES)
    sessions = calendar_sessions(curves)
    marks = replay(sessions)
    panels = summarize(marks)
    write_replay(marks, panels, output)
    write_review(sessions, panels, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build"))
    args = parser.parse_args()
    generate(args.output)
    print(f"Wrote {args.output / 'risk_review.html'} and the hedge repair audit.")
