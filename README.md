# Same Duration, Different Risk

**A euro bond risk lab that measures what matching duration misses, how much hedge exposure buys protection, and where VaR forecasts still fail.**

## Start with the interactive demo

Download [risk_review.html](examples/risk_review.html) and open it in a browser. It works offline with the calculations embedded.

On **14 September 2026**, the key-rate-hedged barbell lost **€29,256**, above its **€18,525** historical VaR and within its separate **€50,000** loss limit. A curve move reconstructed from the three monitored maturities shows a loss of only **€14**. The gap comes from moves between those points. Switch from **8Y proxy only** to **10Y capped at 20% of NAV**, with the same 125% gross cap. Estimated tail loss falls from **€24,155** to **€11,351**. The two 2022 cases remain available as larger stress examples.

[![Risk review with a dated loss breach, observed and fitted curve moves, and a hedge comparison.](examples/risk_review_preview.png)](examples/risk_review.html)

The optimizer gets a harder test on the first observed session of each month. Across those 72 dates and at the same 125% cap, the optimized **8Y proxy-only** policy had slightly worse realized tail loss than the simple capped blend (€43.4k versus €42.4k). Allowing limited 10Y exposure brought that to €17.1k. At 97.5% coverage the realized tail average uses the equivalent of just 1.8 observations, so this is a stress comparison across a small calendar sample. [Hedge repair report](examples/hedge_repair.md) · [Monthly audit CSV](examples/monthly_repair_replay.csv)

## Hedge effectiveness over 1,534 sessions

A walk-forward study from January 2020 through December 2025 revalues the same €100 million constant-maturity barbell under four hedge policies. Each policy is sized at the current ECB curve snapshot and marked against the next observed curve.

| Policy | Median gross hedge / NAV | Daily P&L volatility | Worst one-session loss |
|---|---:|---:|---:|
| Unhedged | 0% | €226,555 | €1,099,673 |
| 5Y DV01 hedge | 103% | €57,473 | €346,210 |
| 125% gross cap | 125% | €14,835 | €117,714 |
| Full key-rate hedge | 200% | €14,559 | €60,213 |

![Four hedge policies plotted against daily volatility and gross exposure, alongside historical and EWMA VaR forecasts for the key-rate hedge in 2022.](examples/hedge_backtest.png)

- **Typical variation and tail losses tell different stories.** The capped hedge comes within €276 of the full key-rate hedge's daily volatility with roughly 75 percentage points less gross hedge exposure. Its worst realized loss is almost twice as large.
- **Zero key-rate DV01 still leaves risk.** The fully hedged barbell's worst day, 30 August 2022, lost €60,213. Moves between the three hedge nodes contributed a €60,632 loss, partly offset by €419 of nonlinear P&L on the interpolated shock.
- **Volatility weighting helped in the 2022 stress window.** The fully hedged barbell breached its 97.5% historical VaR 22 times versus 9 for Gaussian EWMA, with 6.4 expected at nominal coverage. The report includes quantile loss and breach clustering across all four strategies. Over the full sample the five-year hedge had more EWMA breaches despite a lower quantile loss, illustrating why both measures are useful.

[Full walk-forward report](examples/hedge_backtest.md)

## Controlled curve-twist experiment

Two fictional €100 million euro bond portfolios start with the same **€47,861 per bp** of parallel DV01 and take the same five-year hedge. After a curve steepener, the hedged barbell loses **€2.01 million**. The hedged bullet loses **€37,227**. The difference is visible in the key-rate exposures before the shock.

![Grouped bars compare the bullet and barbell's 2Y, 5Y, and 10Y DV01 and their hedged scenario P&L. The barbell loses €2.01 million in the steepener.](examples/curve_risk.png)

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

The curve experiment and walk-forward backtest run offline on Python 3.10+ using the standard library. Run from the repository root.

```bash
python3 -m curve_risk.experiment --output build
python3 -m curve_risk.backtest --output build
python3 -m unittest discover -s tests -v
```

The experiment writes `risk_report.md` and `scenario_pnl.csv`. The backtest writes `hedge_backtest.md` and a daily audit CSV with as-of dates, realized dates, gross exposure, turnover, P&L attribution, VaR and expected shortfall. To regenerate the interactive review and run the optimizer tests, install SciPy in a virtual environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-review.txt
.venv/bin/python -m curve_risk.review --output build
.venv/bin/python -m unittest discover -s tests -v
```

The two study charts can also be regenerated with Matplotlib.

```bash
.venv/bin/python -m pip install matplotlib
.venv/bin/python -m curve_risk.chart --output build/curve_risk.png
.venv/bin/python -m curve_risk.backtest_chart --output build/hedge_backtest.png
```

## Pricing and scenario method

1. **Price the bonds.** Discount each annual coupon and redemption cash flow at its own continuously compounded ECB spot rate, using `exp(−r × t)`. The bullet holds a 5Y 2.25% bond. The barbell holds a 2Y 2.00% bond and a 10Y 2.50% bond.
2. **Match starting risk.** Allocate the barbell's €100 million at market value across the two bonds so its parallel DV01 equals the bullet's. DV01 is half the difference between the PVs under the −1 bp and +1 bp bumps. Effective duration scales DV01 by starting market value and one basis point. Effective convexity uses the corresponding central second difference.
3. **Size one hedge.** Short a different 5Y bond with a 4.00% coupon, sizing face value to offset the shared DV01. Short-sale proceeds sit in zero-duration cash in this instantaneous experiment. Scenario P&L adds the short position's mark-to-market change to the bond portfolio's change.
4. **Measure curve-shape risk.** Bump each of 2Y, 5Y, and 10Y by ±1 bp in turn, interpolating the **shocks** linearly between nodes and holding the endpoint shocks flat outside them. Compare the first-order key-rate P&L estimate with full revaluation. For the historical replay, use the two observed curves directly. Solve the reverse-stress threshold by bisection.

The experiment assumes fictional annual-pay, default-free bonds valued on a coupon date. It isolates benchmark rate risk. The historical replay keeps positions and cash-flow times fixed and excludes carry, roll-down, trade costs, funding and credit spreads.

## Backtest and model validation method

1. **Set the hedge at the as-of snapshot.** Reset the barbell to €100 million and match its parallel DV01 to the bullet at that curve. The five-year hedge offsets the parallel total. The full key-rate hedge uses 2Y, 5Y and 8Y hedge bonds to offset the 2Y, 5Y and 10Y buckets. The 8Y issue is an imperfect proxy for the 10Y holding, so it requires substantial gross exposure.
2. **Apply the gross limit.** Define gross as the sum of absolute hedge-leg market values. Move as far from the five-year hedge toward the full key-rate hedge as the 125% cap allows. Both endpoints are parallel-DV01 neutral to first order, so their blend inherits that property. The cap is an illustrative exposure limit and the blend follows a specified path through the two solutions.
3. **Forecast on the previous 250 moves.** At each as-of date, apply each previously observed daily shift to the current curve and reprice the current positions. Historical VaR uses the empirical loss quantile. Gaussian EWMA uses a zero-mean normal approximation to those scenario losses, with normalized weights and decay 0.94. Expected shortfall uses the empirical worst-tail average or the Gaussian tail mean, respectively.
4. **Score on the next observed curve.** Keep positions and cash-flow times fixed over each mark. Record loss exceptions, breach streaks, peak 20-session counts and mean quantile loss. Split each realized P&L into linear three-node risk, nonlinear P&L on the interpolated shock, and the contribution from the observed shape between those nodes.

The study models daily constant-maturity exposure resets and single-session marks. Gross hedge value measures balance-sheet usage by notional market value as a share of NAV. It gives no estimate of required margin, financing cost, execution feasibility or real fund returns. The results depend on the hedge instruments, the three key nodes, and the ECB curve history in this sample.

## Hedge repair method

- **Diagnose the breach.** Full-revalue the incumbent on the complete next-session curve and again on the three-node interpolation. Their P&L difference quantifies what the three reported buckets miss. The stale snapshot drill checks the as-of date before calculating risk or planning trades.
- **Plan from the as-of snapshot.** Reprice the current book and each candidate hedge under the previous 250 observed curve changes. Minimize empirical 97.5% expected shortfall, subject to zero parallel DV01 and a hard gross cap. Use a signed market value for each hedge and a standard expected-shortfall linear program with a common loss threshold and a nonnegative excess loss per scenario. The limited 10Y case caps that leg at 20% of NAV. [Rockafellar and Uryasev, *Optimization of Conditional Value-at-Risk*](https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf)
- **Score on the next observed curve.** The three incident dates illustrate already-observed losses. The separate calendar sample selects the first observed session of each month by date alone. Each plan uses only earlier observations, and the monthly sample measures one next-session mark per month.
- **Interpret instrument availability.** The fictional 10Y hedge and 10Y holding have the same terminal date and residual coupon differences. Unrestricted access is an idealized illustration of cash-flow matching. The proxy-only and size-limited comparisons expose the role of instrument availability. P&L excludes execution, financing and carry.

## Data

Source: ECB statistics, euro-area AAA-rated government zero-coupon spot rates at 1Y–10Y. The repository includes the ECB API's original CSV for 22–27 September 2022, with published observations and metadata intact. The experiment uses 22 September for calibration and 27 September for the replay, converting the published percentage rates to decimals for pricing. [ECB curve methodology](https://www.ecb.europa.eu/stats/financial_markets_and_interest_rates/euro_area_yield_curves/html/index.en.html) · [Exact API query](https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_1Y+SR_2Y+SR_3Y+SR_4Y+SR_5Y+SR_6Y+SR_7Y+SR_8Y+SR_9Y+SR_10Y?startPeriod=2022-09-22&endPeriod=2022-09-27&format=csvdata)

The walk-forward input is the gzipped original ECB API CSV with 2,295 complete curves from January 2017 through December 2025. The input includes the earlier observations needed to initialize the forecasts. Saturdays, Sundays and other dates without ECB observations are skipped. [Daily history query](https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_1Y+SR_2Y+SR_3Y+SR_4Y+SR_5Y+SR_6Y+SR_7Y+SR_8Y+SR_9Y+SR_10Y?startPeriod=2017-01-01&endPeriod=2025-12-31&format=csvdata)

The recent case uses a separate original ECB API extract with 228 complete curves from 2 January through 20 November 2026. The 2026 case was selected to illustrate between-node exposure. The 2020–2025 calendar comparison uses its original evaluation period. [2026 ECB data query](https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_1Y+SR_2Y+SR_3Y+SR_4Y+SR_5Y+SR_6Y+SR_7Y+SR_8Y+SR_9Y+SR_10Y?startPeriod=2026-01-01&endPeriod=2026-11-23&format=csvdata)

The initial project scope drew inspiration from the [Fixed Income Risk Toolkit](https://github.com/inigomace/fixed-income-risk-toolkit).
