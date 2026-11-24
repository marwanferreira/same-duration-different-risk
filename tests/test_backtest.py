from datetime import date
import unittest

from curve_risk.backtest import (
    CONFIDENCE,
    HISTORY,
    LOOKBACK,
    discount_changes,
    discounted_cashflows,
    evaluate,
    historical_tail,
    quantile_loss,
    shock_pnl,
)
from curve_risk.experiment import STARTING_NAV
from curve_risk.hedges import GROSS_CAP, gross_hedge_value, hedge_policies
from curve_risk.market_data import load_curves
from curve_risk.risk import KEY_TENORS, Portfolio, key_rate_dv01, matched_portfolios


class BacktestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        history = load_curves(HISTORY)
        start = date(2020, 1, 2)
        dates = [day for day in history if day < start][-LOOKBACK - 1:]
        dates.extend(day for day in history if start <= day <= date(2020, 1, 7))
        cls.curves = {day: history[day] for day in dates}
        cls.base = history[max(day for day in dates if day < start)]
        _, cls.barbell = matched_portfolios(cls.base, STARTING_NAV)

    def test_key_rate_hedge_and_gross_cap(self):
        policies = hedge_policies(self.barbell, self.base)
        key_positions = policies["Key-rate hedge"]
        key_rate = Portfolio("Key-rate", (*self.barbell.positions, *key_positions))
        for exposure in key_rate_dv01(key_rate, self.base):
            self.assertAlmostEqual(exposure, 0, delta=0.00001)

        capped_positions = policies["125% gross cap"]
        capped = Portfolio("Capped", (*self.barbell.positions, *capped_positions))
        gross = gross_hedge_value(capped_positions, self.base)
        self.assertLessEqual(gross, GROSS_CAP * STARTING_NAV + 0.01)
        self.assertAlmostEqual(gross, GROSS_CAP * STARTING_NAV, delta=0.03)
        up = capped.pv_change(self.base, self.base.shift((1,), (1.0,)))
        down = capped.pv_change(self.base, self.base.shift((1,), (-1.0,)))
        self.assertAlmostEqual((down - up) / 2, 0, delta=0.01)

    def test_discount_shocks_match_direct_portfolio_revaluation(self):
        _, barbell = matched_portfolios(self.base, STARTING_NAV)
        hedge = hedge_policies(barbell, self.base)["Key-rate hedge"]
        portfolio = Portfolio("Key-rate", (*barbell.positions, *hedge))
        shocked = self.base.shift(KEY_TENORS, (-40.0, 0.0, 75.0))
        realized = shock_pnl(
            discounted_cashflows(portfolio, self.base), discount_changes(self.base, shocked)
        )
        self.assertAlmostEqual(realized, portfolio.pv_change(self.base, shocked), places=6)

    def test_forecasts_exclude_the_realized_shock(self):
        perturbed = self.curves.copy()
        realized_on = date(2020, 1, 2)
        perturbed[realized_on] = perturbed[realized_on].shift(KEY_TENORS, (10.0, 40.0, 60.0))
        original = evaluate(self.curves)
        revised = evaluate(perturbed)
        for before, after in zip(original[:4], revised[:4]):
            self.assertEqual(before.realized_on, realized_on)
            self.assertLess(before.as_of, before.realized_on)
            self.assertNotEqual(before.pnl_eur, after.pnl_eur)
            self.assertEqual(before.historical_var_eur, after.historical_var_eur)
            self.assertEqual(before.ewma_var_eur, after.ewma_var_eur)
        for row in revised:
            explained = row.linear_key_rate_eur + row.nonlinear_pnl_eur + row.within_bucket_pnl_eur
            self.assertAlmostEqual(row.pnl_eur, explained, places=8)

    def test_empirical_tail_and_quantile_loss(self):
        var, es = historical_tail([1.0, 2.0, 3.0, 4.0], 0.625)
        self.assertEqual(var, 3.0)
        self.assertAlmostEqual(es, (4 + 0.5 * 3) / 1.5)
        self.assertAlmostEqual(quantile_loss(100, 90), CONFIDENCE * 10)
        self.assertAlmostEqual(quantile_loss(90, 100), (1 - CONFIDENCE) * 10)


if __name__ == "__main__":
    unittest.main()
