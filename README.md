# Same Duration, Different Risk

[![Risk lab tests](https://github.com/marwanferreira/same-duration-different-risk/actions/workflows/tests.yml/badge.svg)](https://github.com/marwanferreira/same-duration-different-risk/actions/workflows/tests.yml)

**Can two bond portfolios with the same duration react very differently to the same market move?**

> I built two simulated €100m bond portfolios with the same duration and gave them the same five-year hedge. In a curve steepener, the bullet lost **€37,000** and the barbell lost **€2.01 million**.

![Matched duration, different key-rate exposures and hedged P&L under four scenarios.](docs/assets/curve-twist.png)

The barbell still had substantial 10-year exposure. I used real ECB curves to investigate how risk can remain after hedging. Rates can move between the maturities you monitor, and the yields on the bonds you hold can move away from your benchmark. [Controlled experiment](docs/reports/controlled-experiment.md)

**Remember the sequence.** Match duration → apply the same hedge → twist the curve.

[Curve shape demo](docs/index.html) · [Sovereign basis demo](docs/basis.html) · [Methods and data](docs/methodology.md) · [Reproduce](#reproduce)

## Two investigations

Download either HTML file from the repo and open it locally in a browser. Both demos work offline.

| Demo | What to try |
|---|---|
| [Curve shape](docs/index.html) | Replay **14 September 2026**. Three monitored maturities explain just **€14** of a **€29,256** loss. Keep the 125% gross cap fixed and allow limited 10Y exposure to see how the proposed hedge changes. |
| [Sovereign basis](docs/basis.html) | Replay **2 October 2026**. The unhedged book gained **€289k** while the AAA-hedged book lost **€309k**. Toggle the hedge, then stress benchmark rates and the sovereign yield gap independently. |

[Curve shape demo preview](docs/assets/risk-review.png) · [Sovereign basis demo preview](docs/assets/basis-review.png)

## What held up out of sample

**Hedge availability mattered more than sizing the same proxy.** Across 1,534 sessions in 2020–2025, realized 97.5% expected shortfall was **€45.1k** for the simple capped blend and **€46.5k** for the optimizer using the same bonds. The paired interval spans zero. Giving the optimizer limited access to a 10Y bond reduced tail loss to **€20.3k** at the same 125% gross cap. The 228-session 2026 follow-up showed a similar reduction, with fewer tail observations. [Hedge validation report](docs/reports/hedge-validation.md)

![Realized expected shortfall and paired intervals for each hedge policy relative to the capped blend.](docs/assets/hedge-validation.png)

**The 10Y result survived the trading-cost stress.** Daily hedge turnover averaged **0.49% of NAV** for the optimized 8Y proxy and **0.22%** for the simple capped blend in 2020–2025. At an assumed **10 bp per euro traded**, realized tail loss was **€21.2k** with limited 10Y access versus **€45.5k** for the blend. Change the cost assumption in the curve shape demo to see both evaluation periods. [Cost sensitivity chart](docs/assets/hedge-costs.png)

**A two-factor VaR model got the miss rate right but not the timing.** Adding the ECB sovereign basis cut historical exceptions from **712 to 41** against **38.4** expected (Kupiec coverage test p = 0.67), but the misses came in runs: Christoffersen's independence test rejects at p < 0.001. Rescaling the joint scenarios by recent volatility (Hull–White, EWMA 0.94, fixed in advance) passed both tests in 2020–2025 (p = 0.79 and 0.97) with a lower average VaR. In 2026 it reduced exceptions from **12 to 10**, enough to stop failing the coverage test at 5% (p = 0.10 against 0.02). It did not prevent the September–October cluster of **six** exceptions in 20 sessions.

**The 2026 cluster was a short memory, not a new kind of risk.** All six losses came from the sovereign basis widening against AAA, and none was new: applied to the current book, 19 to 238 earlier sessions since 2017 produced a loss at least as large. The 250-session window had spent a calm 2025 forgetting them. Daily basis P&L had a standard deviation of €47k in the 250 sessions before the cluster and €124k inside it. Using every session since 2017 would have caught 2026 at the right rate (5 exceptions against 5.7), but it fails in 2020–2025, missing too rarely and in runs. A stressed window almost never misses, at two to three times the VaR. Scaling the full history by volatility is the best model in 2020–2025 (39 exceptions, both tests passed), but it misses 2026 too: it shrinks the large old moves to today's calm volatility, which is what made the unscaled history work. No window passes everywhere. The report shows the trade-off and checks that the result holds for decays from 0.90 to 0.99. [Sovereign basis report](docs/reports/sovereign-basis.md)

![ECB sovereign basis history, VaR exception rates by model, and the cluster of joint-model exceptions in 2026.](docs/assets/sovereign-basis.png)

The [VaR backtest](docs/reports/var-backtest.md) also compares historical and Gaussian EWMA forecasts.

## Reproduce

From the repository root with Python 3.10 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[plots]'
python -m curve_risk --plots
python -m unittest discover -s tests -v
```

The build runs offline after dependency installation and writes both labs, PNGs, Markdown reports, and dated audit CSVs to `build/`.

| Path | Contents |
|---|---|
| `curve_risk/` | Pricing, scenario attribution, hedge optimization, validation, and report generation |
| `curve_risk/data/` | Original compressed ECB AAA and all-ratings spot-curve extracts |
| `docs/` | Standalone browser labs, published figures, and research reports |
| `tests/` | Pricing, model timing, hedge constraints, attribution, and validation checks |

Holdings, hedge availability, and limits are illustrative. Trading charges are scenario assumptions. Financing, carry, and issuer-level risk are outside the study. [Methods, limitations, and data provenance](docs/methodology.md)
