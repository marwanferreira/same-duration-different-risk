"""Price annual euro cash flows and measure sensitivities in EUR per basis point."""

from dataclasses import dataclass
from math import exp, fsum

BP = 0.0001
KEY_TENORS = (2, 5, 10)


@dataclass(frozen=True)
class SpotCurve:
    """Continuously compounded decimal spot rates at yearly tenors from 1Y."""

    rates: tuple[float, ...]

    def discount(self, year: int) -> float:
        return exp(-self.rates[year - 1] * year)

    def shift(self, nodes: tuple[int, ...], shocks_bp: tuple[float, ...]) -> "SpotCurve":
        """Interpolate yield shocks linearly, with flat extrapolation at the ends."""
        return SpotCurve(tuple(
            rate + BP * interpolate(year, nodes, shocks_bp)
            for year, rate in enumerate(self.rates, start=1)
        ))


def interpolate(year: int, nodes: tuple[int, ...], values: tuple[float, ...]) -> float:
    if year <= nodes[0]:
        return values[0]

    for index, right in enumerate(nodes[1:], start=1):
        if year <= right:
            left = nodes[index - 1]
            weight = (year - left) / (right - left)
            return values[index - 1] + weight * (values[index] - values[index - 1])

    return values[-1]


@dataclass(frozen=True)
class Bond:
    """Fixed coupon, par redemption, and valuation on an annual coupon date."""

    maturity: int
    coupon: float

    def cashflows(self) -> tuple[float, ...]:
        """Annual payments per EUR 1 of face, ending at maturity."""
        return (self.coupon,) * (self.maturity - 1) + (1 + self.coupon,)

    def price(self, curve: SpotCurve) -> float:
        """Present value in EUR per EUR 1 of face value."""
        return fsum(
            payment * curve.discount(year)
            for year, payment in enumerate(self.cashflows(), start=1)
        )


@dataclass(frozen=True)
class Position:
    bond: Bond
    face: float

    def value(self, curve: SpotCurve) -> float:
        return self.face * self.bond.price(curve)


@dataclass(frozen=True)
class Portfolio:
    name: str
    positions: tuple[Position, ...]

    def value(self, curve: SpotCurve) -> float:
        return fsum(position.value(curve) for position in self.positions)

    def pv_change(self, base: SpotCurve, shocked: SpotCurve) -> float:
        return fsum(position.value(shocked) - position.value(base) for position in self.positions)


@dataclass(frozen=True)
class ParallelRisk:
    dv01: float
    duration: float
    convexity: float


def parallel_risk(portfolio: Portfolio, curve: SpotCurve) -> ParallelRisk:
    base_value = portfolio.value(curve)
    up = portfolio.pv_change(curve, curve.shift((1,), (1.0,)))
    down = portfolio.pv_change(curve, curve.shift((1,), (-1.0,)))
    dv01 = (down - up) / 2
    return ParallelRisk(dv01, dv01 / (base_value * BP), (up + down) / (base_value * BP**2))


def key_rate_dv01(portfolio: Portfolio, curve: SpotCurve) -> tuple[float, ...]:
    sensitivities = []
    for key_index in range(len(KEY_TENORS)):
        bumps = tuple(float(index == key_index) for index in range(len(KEY_TENORS)))
        up = portfolio.pv_change(curve, curve.shift(KEY_TENORS, bumps))
        down = portfolio.pv_change(curve, curve.shift(KEY_TENORS, tuple(-bump for bump in bumps)))
        sensitivities.append((down - up) / 2)
    return tuple(sensitivities)


def matched_portfolios(curve: SpotCurve, market_value: float) -> tuple[Portfolio, Portfolio]:
    short = Bond(2, 0.020)
    belly = Bond(5, 0.0225)
    long = Bond(10, 0.025)

    def scaled(bond: Bond, value: float) -> Position:
        return Position(bond, value / bond.price(curve))

    bullet = Portfolio("Bullet", (scaled(belly, market_value),))
    short_risk, long_risk = (
        parallel_risk(Portfolio("Single bond", (scaled(bond, market_value),)), curve).dv01
        for bond in (short, long)
    )
    target_risk = parallel_risk(bullet, curve).dv01
    long_weight = (target_risk - short_risk) / (long_risk - short_risk)
    if not 0 < long_weight < 1:
        raise ValueError("The wing bonds must bracket the bullet's DV01 per euro of market value.")
    barbell = Portfolio("Barbell", (
        scaled(short, market_value * (1 - long_weight)),
        scaled(long, market_value * long_weight),
    ))
    return bullet, barbell


def five_year_hedge(target_dv01: float, curve: SpotCurve) -> Position:
    """Size a short in a different five-year issue to offset parallel DV01."""
    hedge_bond = Bond(5, 0.040)
    unit = Portfolio("Hedge per euro face", (Position(hedge_bond, 1.0),))
    return Position(hedge_bond, -target_dv01 / parallel_risk(unit, curve).dv01)


def long_end_loss_threshold(
    hedged_barbell: Portfolio, curve: SpotCurve, loss_eur: float, max_shock_bp: float = 300
) -> float:
    """Solve for a loss under the 10Y bump with 2Y and 5Y pinned.

    The five-year short and shorter cash flows are unchanged. The remaining
    cash flows are long, so the loss increases monotonically with the bump.
    """
    def loss(shock_bp: float) -> float:
        scenario = curve.shift(KEY_TENORS, (0.0, 0.0, shock_bp))
        return -hedged_barbell.pv_change(curve, scenario)

    if not 0 < loss_eur <= loss(max_shock_bp):
        raise ValueError("The target loss must be positive and inside the shock bracket.")
    low, high = 0.0, max_shock_bp
    while high - low > 0.000001:
        mid = (low + high) / 2
        if loss(mid) < loss_eur:
            low = mid
        else:
            high = mid
    return (low + high) / 2
