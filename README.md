# Same Duration, Different Risk

**A fixed-income risk lab that reconstructs a hedge failure, tests the repair, and checks whether it holds up on the next yield curve.**

[Interactive demo](docs/index.html) · [Daily validation](docs/reports/hedge-validation.md) · [Methods](docs/methodology.md) · [Reproduce](#reproduce)

## One curve move, one hedge problem

On **14 September 2026**, a simulated €100m bond fund lost **€29,256** on the observed ECB curve. A curve move reconstructed from the **2Y, 5Y and 10Y** hedge nodes implied a loss of just **€14**. The actual replay loss exceeded the fund's **€18,525** historical VaR and stayed inside its separate **€50,000** loss limit.

Download [`docs/index.html`](docs/index.html) and open it in a browser. Switch from **8Y proxy only** to **10Y capped at 20% of NAV**, holding the gross cap at **125%**. The estimated average loss in the worst 2.5% of scenarios drops from **€24,155** to **€11,351**. Select **Reveal replay P&L** to see the next-session mark. The case picker also includes the larger 2022 stress events and a stale-data drill. [Case results](docs/reports/review-cases.md)

[![Offline euro bond risk review showing the September 2026 VaR exception, observed and interpolated curve shifts, and hedge controls.](docs/assets/risk-review.png)](docs/index.html)

## Did the repair hold up?

Each policy was sized from the **previous 250 observed curve changes** and tested on the **next ECB curve**. All four policies used the same 125% gross cap. The replay covers **1,534 historical sessions** and a separately reported **228-session 2026 follow-up**.

![Realized expected shortfall by hedge policy, with paired 95% intervals for changes versus the capped blend in each period.](docs/assets/hedge-validation.png)

- **The same instruments gave no clear optimizer advantage.** The 8Y proxy optimizer's realized expected shortfall was €46.5k versus €45.1k for the simple capped blend in 2020–2025. The paired interval spans zero in both periods.
- **Limited access to the 10Y bond cut tail losses by about half.** Realized expected shortfall fell to €20.3k in 2020–2025 and €10.9k in 2026, versus €45.1k and €23.6k for the capped blend. The 2026 estimate rests on roughly six tail observations.
- **Unrestricted access is a cash-flow matching benchmark.** The simulated 10Y hedge shares the holding's maturity, so this result shows the effect of a close cash-flow match under the study's pricing assumptions.

## Behind the demo

| Study | What it shows |
|---|---|
| [Controlled curve twist](docs/reports/controlled-experiment.md) | Two €100m portfolios share parallel DV01 and take the same 5Y hedge. The steepener leaves the bullet down €37k and the barbell down €2.01m. [Plot](docs/assets/curve-twist.png) |
| [VaR backtest](docs/reports/var-backtest.md) | Historical and Gaussian EWMA VaR are scored on the same future marks. On the full key-rate hedge in 2022, they recorded 22 and 9 exceptions respectively, against 6.4 expected. [Plot](docs/assets/var-backtest.png) |
| [Hedge repair validation](docs/reports/hedge-validation.md) | Expected-shortfall optimization under parallel DV01 and gross exposure constraints, with paired block-bootstrap intervals. |

## Reproduce

Run from the repository root with Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[plots]'
python -m curve_risk --plots
python -m unittest discover -s tests -v
```

The build writes the demo, reports, plots, and dated CSV audit trails to `build/`. After dependency installation, the build runs offline on the bundled ECB data.

| Path | Contents |
|---|---|
| `curve_risk/` | Pricing, risk attribution, constrained hedge optimization, and report generation |
| `curve_risk/data/` | Original ECB spot-curve extracts with published values and metadata |
| `docs/` | Browser demo, figures, methods, and reference reports |
| `tests/` | Pricing, forecast timing, optimizer constraints, and replay checks |

Holdings, hedge availability and limits are illustrative. The study revalues fixed cash flows on observed curves and excludes carry, financing, trading costs, and credit spreads. [Methodology, limitations and data provenance](docs/methodology.md)
