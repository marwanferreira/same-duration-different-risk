import math
import unittest

from curve_risk.experiment import LOSS_BUDGET, STARTING_NAV, run_experiment
from curve_risk.risk import Bond, KEY_TENORS, SpotCurve, key_rate_dv01, parallel_risk


class CurveRiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.experiment = run_experiment()

    def test_cashflows_use_their_own_discount_rates(self):
        curve = SpotCurve((0.02, 0.03))
        expected = 0.04 * math.exp(-0.02) + 1.04 * math.exp(-0.06)
        self.assertAlmostEqual(Bond(2, 0.04).price(curve), expected)

    def test_key_rate_bumps_reconstruct_a_parallel_move(self):
        curve = self.experiment.curve
        parallel = curve.shift((1,), (1.0,))
        reconstructed = curve
        for index in range(len(KEY_TENORS)):
            bump = tuple(float(key == index) for key in range(len(KEY_TENORS)))
            reconstructed = reconstructed.shift(KEY_TENORS, bump)
        for actual, expected in zip(reconstructed.rates, parallel.rates):
            self.assertAlmostEqual(actual, expected, places=14)

    def test_portfolios_match_nav_and_parallel_dv01(self):
        bullet, barbell = self.experiment.portfolios
        curve = self.experiment.curve
        for portfolio in (bullet, barbell):
            self.assertAlmostEqual(portfolio.value(curve), STARTING_NAV, places=6)
            dv01 = parallel_risk(portfolio, curve).dv01
            self.assertGreater(dv01, 0)
            self.assertAlmostEqual(sum(key_rate_dv01(portfolio, curve)), dv01, delta=0.01)
        self.assertAlmostEqual(
            parallel_risk(bullet, curve).dv01, parallel_risk(barbell, curve).dv01, places=6
        )

    def test_one_hedge_neutralizes_parallel_dv01_in_both_funds(self):
        bullet, barbell = self.experiment.hedged
        self.assertEqual(bullet.positions[-1], barbell.positions[-1])
        self.assertNotEqual(bullet.positions[0].bond.coupon, bullet.positions[-1].bond.coupon)
        curve = self.experiment.curve
        for portfolio in (bullet, barbell):
            up = portfolio.pv_change(curve, curve.shift((1,), (1.0,)))
            down = portfolio.pv_change(curve, curve.shift((1,), (-1.0,)))
            self.assertAlmostEqual((down - up) / 2, 0.0, places=6)

    def test_stress_results_reconcile_and_show_hedged_divergence(self):
        for row in self.experiment.results:
            self.assertAlmostEqual(row.unhedged_eur + row.hedge_eur, row.hedged_eur, places=6)

        bullet, barbell = [row for row in self.experiment.results if row.scenario == "Steepener"]
        self.assertLess(abs(bullet.hedged_eur), 50_000)
        self.assertLess(barbell.hedged_eur, -1_900_000)
        self.assertGreater(barbell.hedged_eur, barbell.hedged_linear_eur)

    def test_reverse_stress_reprices_to_target_loss(self):
        curve = self.experiment.curve
        shocked = curve.shift(KEY_TENORS, (0.0, 0.0, self.experiment.loss_threshold_bp))
        self.assertAlmostEqual(
            self.experiment.hedged[1].pv_change(curve, shocked), -LOSS_BUDGET, delta=0.02
        )
        self.assertEqual(self.experiment.hedged[0].pv_change(curve, shocked), 0.0)


if __name__ == "__main__":
    unittest.main()
