# Same Duration, Different Risk

**A fixed-income risk lab for curve shape, sovereign basis, and out-of-sample hedge validation.** Two offline demos pair observed ECB curves with hypothetical €100m portfolios.

[Curve shape demo](docs/index.html) · [Sovereign basis demo](docs/basis.html) · [Methods and data](docs/methodology.md) · [Reproduce](#reproduce)

## Two investigations

Download either HTML file from the repo and open it locally in a browser. Both demos work offline.

| Demo | What to try |
|---|---|
| [Curve shape](docs/index.html) | Replay **14 September 2026**. Three monitored maturities explain just **€14** of a **€29,256** loss. Keep the 125% gross cap fixed and allow limited 10Y exposure to see how the proposed hedge changes. |
| [Sovereign basis](docs/basis.html) | Replay **2 October 2026**. The unhedged book gained **€289k** while the AAA-hedged book lost **€309k**. Toggle the hedge, then stress benchmark rates and the sovereign yield gap independently. |

[![Curve shape demo showing the September 2026 VaR exception, curve movements, and hedge controls.](docs/assets/risk-review.png)](docs/index.html)

## What held up out of sample

**Hedge availability mattered more than sizing the same proxy.** Across 1,534 sessions in 2020–2025, realized 97.5% expected shortfall was **€45.1k** for the simple capped blend and **€46.5k** for the optimizer using the same bonds. The paired interval spans zero. Giving the optimizer limited access to a 10Y bond reduced tail loss to **€20.3k** at the same 125% gross cap. The 228-session 2026 follow-up showed a similar reduction, with fewer tail observations. [Hedge validation report](docs/reports/hedge-validation.md)

![Realized expected shortfall and paired intervals for each hedge policy relative to the capped blend.](docs/assets/hedge-validation.png)

**A two-factor VaR model caught more of the risk, and its remaining misses clustered.** Adding the ECB sovereign basis cut historical exceptions from **712 to 41**, against **38.4** expected. In 2026 it still recorded **12** exceptions, and **six** fell in one 20-session window. Both models used the previous 250 observations and were scored on the same next-session P&L. [Sovereign basis report](docs/reports/sovereign-basis.md) · [Demo preview](docs/assets/basis-review.png)

![ECB sovereign basis history, VaR exception rates by model, and the cluster of joint-model exceptions in 2026.](docs/assets/sovereign-basis.png)

The [controlled curve-twist experiment](docs/reports/controlled-experiment.md) matches the portfolios' starting DV01 to isolate different sensitivities by maturity. The [VaR backtest](docs/reports/var-backtest.md) compares historical and Gaussian EWMA forecasts.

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

Holdings, hedge availability, and limits are illustrative. The study excludes financing, execution costs, carry, and issuer-level risk. [Methods, limitations, and data provenance](docs/methodology.md)
