# Same Duration, Different Risk

**A Python experiment in what a five-year bond hedge leaves behind.**

Two fictional €100 million euro bond portfolios start with the same **€47,861 per bp** of parallel DV01 and take the same five-year hedge. After a curve steepener, the hedged barbell loses **€2.01 million**. The hedged bullet loses **€37,227**. The difference is visible in the key-rate exposures before the shock.

![Grouped bars compare the bullet and barbell's 2Y, 5Y, and 10Y DV01 and their hedged scenario P&L. The barbell loses €2.01 million in the steepener.](examples/curve_risk.png)

## Risk review

| Scenario | 2Y / 5Y / 10Y move | Bullet before hedge | Barbell before hedge | Bullet after hedge | Barbell after hedge |
|---|---:|---:|---:|---:|---:|
| Parallel sell-off | +50 / +50 / +50 bp | −€2,363,909 | −€2,347,623 | +€362 | +€16,648 |
| Steepener | −40 / 0 / +75 bp | +€53,766 | −€1,919,865 | −€37,227 | **−€2,010,858** |
| Flattener | +75 / 0 / −40 bp | −€99,830 | +€437,878 | +€69,121 | +€606,830 |
| ECB curve replay | +13.9 / +17.7 / +19.0 bp | −€838,140 | −€837,206 | −€3,641 | −€2,707 |

- **Parallel risk.** The hedge neutralizes first-order parallel DV01 for both portfolios. The small P&L in the +50 bp scenario comes from their residual nonlinear rate exposure.
- **Curve-shape risk.** The steepener holds 5Y fixed. The barbell still has about €33,472 per bp of 10Y DV01, enough for the long-end sell-off to overwhelm the gain from lower short-end yields. The five-year hedge has coupon cash flows before maturity, so it also moves when the short end shifts.
- **Historical replay.** The two September 2022 ECB snapshots are a check against observed curves. This particular move leaves both hedges close to flat. The engine reprices all ten observed tenors, with three shown in the table.
- **Reverse stress.** With 2Y and 5Y fixed, a **+15.05 bp** move at 10Y takes the hedged barbell to a **€500,000** loss, or 50 bp of starting NAV. This is a scenario threshold for that shock shape.

[Generated risk report](examples/risk_report.md) · [Scenario P&L CSV](examples/scenario_pnl.csv)

## Run it

The report and tests run offline on Python 3.10+ using the standard library. Run from the repository root.

```bash
python3 -m curve_risk.experiment --output build
python3 -m unittest discover -s tests -v
```

The report command writes `build/risk_report.md` and `build/scenario_pnl.csv`. To regenerate the figure with Matplotlib in a virtual environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install matplotlib
.venv/bin/python -m curve_risk.chart --output build/curve_risk.png
```

## Method

1. **Price the bonds.** Discount each annual coupon and redemption cash flow at its own continuously compounded ECB spot rate, using `exp(−r × t)`. The bullet holds a 5Y 2.25% bond. The barbell holds a 2Y 2.00% bond and a 10Y 2.50% bond.
2. **Match starting risk.** Allocate the barbell's €100 million at market value across the two bonds so its parallel DV01 equals the bullet's. DV01 is half the difference between the PVs under the −1 bp and +1 bp bumps. Effective duration scales DV01 by starting market value and one basis point. Effective convexity uses the corresponding central second difference.
3. **Size one hedge.** Short a different 5Y bond with a 4.00% coupon, sizing face value to offset the shared DV01. Short-sale proceeds sit in zero-duration cash in this instantaneous experiment. Scenario P&L adds the short position's mark-to-market change to the bond portfolio's change.
4. **Measure curve-shape risk.** Bump each of 2Y, 5Y, and 10Y by ±1 bp in turn, interpolating the **shocks** linearly between nodes and holding the endpoint shocks flat outside them. Compare the first-order key-rate P&L estimate with full revaluation. For the historical replay, use the two observed curves directly. Solve the reverse-stress threshold by bisection.

The experiment assumes fictional annual-pay, default-free bonds valued on a coupon date. It isolates benchmark rate risk. The historical replay keeps positions and cash-flow times fixed and excludes carry, roll-down, trade costs, funding and credit spreads.

## Data

Source: ECB statistics, euro-area AAA-rated government zero-coupon spot rates at 1Y–10Y. The repository includes the ECB API's original CSV for 22–27 September 2022, with published observations and metadata intact. The experiment uses 22 September for calibration and 27 September for the replay, converting the published percentage rates to decimals for pricing. [ECB curve methodology](https://www.ecb.europa.eu/stats/financial_markets_and_interest_rates/euro_area_yield_curves/html/index.en.html) · [Exact API query](https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_1Y+SR_2Y+SR_3Y+SR_4Y+SR_5Y+SR_6Y+SR_7Y+SR_8Y+SR_9Y+SR_10Y?startPeriod=2022-09-22&endPeriod=2022-09-27&format=csvdata)
