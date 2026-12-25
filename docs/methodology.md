# Methods and data

[Project overview](../README.md) · [Curve shape lab](index.html) · [Sovereign basis lab](basis.html) · [Daily validation](reports/hedge-validation.md)

## Pricing and P&L attribution

The portfolio holds fictional annual-pay EUR fixed-coupon bonds. The bullet holds a 5Y 2.25% bond. The barbell holds 2Y 2.00% and 10Y 2.50% bonds. Each annual coupon and redemption is discounted at its own continuously compounded ECB spot rate, using the factor `exp(-r × t)`. The controlled setup matches starting market value (€100m) and parallel DV01 across the portfolios.

Parallel DV01 is half the difference between portfolio values under −1 bp and +1 bp parallel bumps. Effective duration divides DV01 by market value and one basis point. Effective convexity uses the central second difference. To compute 2Y, 5Y and 10Y key-rate DV01, bump each node in turn, interpolate the bumps linearly, and keep endpoint shocks flat outside the key nodes.

For a given observed curve change, the daily attribution is additive.

| Component | Calculation |
|---|---|
| Linear key-rate P&L | Negative sum of each node's DV01 times its observed shock |
| Nonlinear P&L | Revalue the three-node interpolated curve and subtract the linear estimate |
| Between-node P&L | Revalue all ten observed tenors and subtract the interpolated revaluation |

Scenario P&L includes the signed mark-to-market change of each hedge bond. Cash earns zero over the session. The standalone controlled experiment also reverses a long-end-only shock to solve for a €500,000 loss. [Controlled experiment](reports/controlled-experiment.md) · [Scenario chart](assets/curve-twist.png)

## Daily validation

The as-of snapshot fixes holdings and hedge quantities before the next observed ECB curve arrives. The engine resets the barbell to €100m and constant maturities on each new as-of date. It uses the previous 250 observed curve changes as shocks on the current curve. A bond's scenario P&L is fully repriced and is linear in the signed position size.

### Hedge comparison

The **capped blend** follows a path between a single 5Y duration hedge and a full key-rate hedge. It moves toward the key-rate hedge until the gross market value cap binds. The full key-rate hedge uses 2Y, 5Y and 8Y hedge bonds. The 8Y leg carries exposure to the 10Y node under the interpolation, and remains an imperfect proxy for cash flows after year eight.

The optimizer minimizes empirical 97.5% expected shortfall subject to zero parallel DV01 and gross hedge market value of at most 125% of starting NAV. Signed weights use market value as a fraction of NAV. For threshold `z`, scenario loss `Lᵢ` and 250 scenarios, the objective is:

```text
minimize  z + sum(max(Lᵢ − z, 0)) / (250 × (1 − 0.975))
```

The linear program represents the excess losses and absolute hedge weights with nonnegative variables. A small gross-exposure tie breaker stabilizes the solution. The hedge menus use an 8Y proxy, add a 10Y issue with a 20%-of-NAV position cap, or make that 10Y issue available subject to the overall gross limit. The unrestricted 10Y issue shares the holding's maturity and has a different coupon. That menu illustrates almost matched cash flows in the hypothetical book. [Rockafellar and Uryasev, *Optimization of Conditional Value-at-Risk*](https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf)

The validation scores every eligible next-session mark in 2020–2025 and January–November 2026. The four investigation dates were chosen for illustration. Expected shortfall uses the fractional mass at the boundary of the empirical 2.5% upper loss tail. The paired bootstrap resamples aligned 20-session blocks within each period, with 2,000 draws and a fixed seed. The report shows percentile intervals for each policy's ES minus the capped blend's ES. The intervals depend on the chosen block length and the sample. The 228-session follow-up has the equivalent of 5.7 tail observations. [Validation results](reports/hedge-validation.md)

### Trading-cost sensitivity

For each policy, compute the difference between today's target hedge face amounts and the previous target amounts. Net changes within each bond, mark their absolute sizes at today's curve, and sum across hedge legs. The first observation assumes the hedge is already held. Each next-session P&L is reduced by this gross turnover value times an assumed 0, 2, 5, or 10 bp charge per euro traded. Recompute empirical expected shortfall from these adjusted losses.

Each policy keeps the same allocations at every charge. The sensitivity isolates hedge-leg changes in a constant-maturity replay and uses illustrative charges. Cash-bond rebalancing, financing, carry, bid–ask variation and market impact remain outside the estimates. [Cost comparison](assets/hedge-costs.png)

### VaR forecasts

Historical VaR uses the empirical 97.5% quantile from the same full-revaluation scenario losses. The Gaussian EWMA model uses normalized weights with 0.94 decay and a zero-mean normal approximation. Both forecast the next observed session. Evaluation records exception counts, consecutive runs, the peak count in 20 sessions, and mean quantile loss. The illustrative €50,000 escalation limit in the demo is a separate control. A date mismatch in the stale-input drill withholds the case results. [VaR backtest](reports/var-backtest.md) · [VaR chart](assets/var-backtest.png) · [Interactive case results](reports/review-cases.md)

## Sovereign basis experiment

This experiment prices a separate €100m barbell on the ECB **all-ratings** euro-area sovereign curve. It hedges three benchmark key rates with 2Y, 5Y and 10Y bonds priced on the **AAA** curve. Even with the hedge, the holdings are exposed to the difference between the two curves. Define the all-ratings yield as `R + S`, where `R` is the AAA spot rate and `S` is the observed all-ratings-minus-AAA basis at the same tenor.

For each fixed book and hedge, value the portfolio in four states. The two factors are the benchmark curve and the basis. Reprice with both unchanged, with each factor changed on its own, and with both changed together. Average each factor's marginal P&L across the two possible orders. This two-factor Shapley attribution splits the nonlinear interaction evenly and reconciles to full revaluation. Positive DV01 is expressed as euro loss per basis point of a small upward move.

Both historical VaR models use the same as-of holdings, the same previous 250 dates, and the same next-session hedged P&L for scoring. Benchmark-only VaR holds the basis fixed. Joint VaR replays benchmark and basis shocks from the same historical dates, preserving dependence between them. The difference in forecast performance measures the impact of this omitted factor in the simulated book. A third model rescales the joint scenario losses by the ratio of the current EWMA volatility of those losses to the volatility known before each scenario (decay 0.94, seeded with the first 20 losses), following [Hull and White, *Incorporating volatility updating into the historical simulation method for value-at-risk*](https://www.risk.net/journal-of-risk/2161156/incorporating-volatility-updating-into-the-historical-simulation-method-for-value-at-risk). It is scored on the same sessions. Each model is tested with Kupiec's proportion-of-failures test (is the exception rate 2.5%?) and Christoffersen's first-order independence test (does an exception change the chance of one on the next session?), both likelihood ratios against a chi-squared distribution with one degree of freedom. Back-to-back exceptions and the peak count in 20 sessions are reported as descriptive clustering diagnostics. The independence test only sees consecutive-session dependence, so a cluster spread over several weeks, such as September–October 2026, can pass it.

To separate short memory from new risk, the report also scores the same joint scenarios with every prior session since 2017 and with a stressed window: the 250-session window with the highest VaR for the current book, searched at 21-session steps. Both use only sessions before the forecast date. A fifth variant applies the volatility scaling to every prior session, and the 250-session scaled model is re-run with decays of 0.90, 0.97 and 0.99 as a sensitivity check; the reported decay stays 0.94. [Sovereign basis results](reports/sovereign-basis.md)

The exception-concentration check scans full 20-session windows in the 2026 follow-up. It reports the earliest window tied for the maximum count. The window is selected after observing the losses and gives a descriptive view of clustering.

The ECB all-ratings curve includes AAA issuers. Its difference from the AAA curve is an aggregate sovereign basis that can reflect issuer mix, liquidity and credit effects. The laboratory models hypothetical cash flows at the two fitted curves. The stress controls apply parallel shifts to each factor and keep the cash-flow amounts and timing fixed.

## Data provenance

Source: ECB statistics. Daily 1Y–10Y euro-area AAA government zero-coupon spot rates, published as continuously compounded percent per annum. The reader converts percentages to decimals and rejects duplicate, nonfinite or incomplete curve snapshots. Dates without observations are absent. The data below are bundled as compressed copies of the original CSV responses. [ECB methodology](https://www.ecb.europa.eu/stats/financial_markets_and_interest_rates/euro_area_yield_curves/html/index.en.html) · [ECB reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html)

| File | Coverage and use |
|---|---|
| [`ecb_aaa_history.csv.gz`](../curve_risk/data/ecb_aaa_history.csv.gz) | 2,295 complete curves from 2 January 2017 to 31 December 2025. Includes the September 2022 controlled experiment, forecast warm-up and historical evaluation. [API query](https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_1Y+SR_2Y+SR_3Y+SR_4Y+SR_5Y+SR_6Y+SR_7Y+SR_8Y+SR_9Y+SR_10Y?startPeriod=2017-01-01&endPeriod=2025-12-31&format=csvdata) |
| [`ecb_aaa_2026.csv.gz`](../curve_risk/data/ecb_aaa_2026.csv.gz) | 228 complete curves from 2 January to 20 November 2026. Used for the later-period evaluation and the September 2026 case. [API query](https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_1Y+SR_2Y+SR_3Y+SR_4Y+SR_5Y+SR_6Y+SR_7Y+SR_8Y+SR_9Y+SR_10Y?startPeriod=2026-01-01&endPeriod=2026-11-23&format=csvdata) |
| [`ecb_all_ratings.csv.gz`](../curve_risk/data/ecb_all_ratings.csv.gz) | 2,523 complete curves from 2 January 2017 through 20 November 2026, matched to the AAA calendar in the basis experiment. [API query](https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_C.SV_C_YM.SR_1Y+SR_2Y+SR_3Y+SR_4Y+SR_5Y+SR_6Y+SR_7Y+SR_8Y+SR_9Y+SR_10Y?startPeriod=2017-01-01&endPeriod=2026-11-20&format=csvdata) |

## Scope

The marks isolate benchmark and aggregate basis risk in hypothetical bonds with fixed cash-flow times. Estimates exclude carry, issuer-level spreads, roll-down, financing, repo availability and instrument-specific execution costs. Gross hedge market value is an exposure constraint. The replay measures one-session changes under daily constant-maturity resets and does not model a self-financing fund. The initial project scope drew inspiration from the [Fixed Income Risk Toolkit](https://github.com/inigomace/fixed-income-risk-toolkit).
