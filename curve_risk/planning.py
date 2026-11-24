"""Minimize historical expected shortfall under DV01 and gross hedge limits."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog

from .backtest import CONFIDENCE, discounted_cashflows, historical_tail, shock_pnl
from .hedges import LADDER
from .risk import BP, Bond, Portfolio, Position, SpotCurve, parallel_risk


DIRECT_BOND = Bond(10, 0.035)
HEDGE_SETS = {
    "proxy": (LADDER, {}),
    "limited": ((*LADDER, DIRECT_BOND), {DIRECT_BOND: 0.20}),
    "direct": ((*LADDER, DIRECT_BOND), {}),
}
MENU_LABELS = {
    "proxy": "8Y proxy only",
    "limited": "10Y capped at 20% of NAV",
    "direct": "10Y available",
}


@dataclass(frozen=True)
class HedgePlan:
    legs: tuple[Position, ...]
    expected_shortfall: float


def optimize_hedge(
    holding: Portfolio,
    curve: SpotCurve,
    scenarios: list[tuple[float, ...]],
    instruments: tuple[Bond, ...],
    gross_cap: float,
    leg_caps: dict[Bond, float] | None = None,
) -> HedgePlan:
    """Solve for signed hedge market values as fractions of fund NAV."""
    nav = holding.value(curve)
    pnl_unit = BP * nav  # One basis point of NAV in euros.
    book = discounted_cashflows(holding, curve)
    legs = tuple(Position(bond, nav / bond.price(curve)) for bond in instruments)
    units = tuple(Portfolio("Unit hedge", (leg,)) for leg in legs)
    count, samples = len(legs), len(scenarios)
    unit_flows = [discounted_cashflows(unit, curve) for unit in units]
    book_losses = np.array([-shock_pnl(book, move) / pnl_unit for move in scenarios])
    leg_losses = np.array([
        [-shock_pnl(flows, move) / pnl_unit for flows in unit_flows]
        for move in scenarios
    ])
    sensitivities = np.array([parallel_risk(unit, curve).dv01 / pnl_unit for unit in units])

    # Variables are positive and negative hedge weights, a loss threshold,
    # and nonnegative excess losses for the individual historical scenarios.
    split = 2 * count
    objective = np.zeros(split + 1 + samples)
    objective[:split] = 1e-7  # Prefer less gross exposure at a numerical tie.
    objective[split] = 1
    objective[split + 1:] = 1 / ((1 - CONFIDENCE) * samples)

    limits = np.zeros((samples + 1, len(objective)))
    limits[:-1, :count] = leg_losses
    limits[:-1, count:split] = -leg_losses
    limits[:-1, split] = -1
    limits[:-1, split + 1:] = -np.eye(samples)
    limits[-1, :split] = 1
    dv01 = np.zeros((1, len(objective)))
    dv01[0, :count], dv01[0, count:split] = sensitivities, -sensitivities

    per_leg_bounds = [(0, (leg_caps or {}).get(bond)) for bond in instruments]
    solution = linprog(
        objective,
        A_ub=limits, b_ub=np.r_[-book_losses, gross_cap],
        A_eq=dv01, b_eq=[-parallel_risk(holding, curve).dv01 / pnl_unit],
        bounds=per_leg_bounds * 2 + [(None, None)] + [(0, None)] * samples,
        method="highs",
    )
    if not solution.success:
        raise ValueError(f"Hedge optimization failed at the {gross_cap:.0%} gross cap: {solution.message}")

    weights = solution.x[:count] - solution.x[count:split]
    hedge = tuple(Position(leg.bond, leg.face * float(weight)) for leg, weight in zip(legs, weights))
    losses = (book_losses + leg_losses @ weights).tolist()
    _, es = historical_tail(losses, CONFIDENCE)
    return HedgePlan(hedge, es * pnl_unit)
