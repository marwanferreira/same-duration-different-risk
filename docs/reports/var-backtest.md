# Walk-forward hedge review

Realized sessions 2020-01-02 through 2025-12-31. Source: ECB statistics. NAV is €100,000,000 per strategy.

## Hedge effectiveness

| Window | Hedge | Sessions | Daily P&L vol | Worst day | Worst date | Median gross hedge / NAV | Median hedge turnover / NAV |
|---|---|---:|---:|---:|---|---:|---:|
| Full evaluation | Unhedged | 1534 | €226,555 | -€1,099,673 | 2023-03-14 | 0.00% | 0.00% |
| Full evaluation | 5Y DV01 hedge | 1534 | €57,473 | -€346,210 | 2022-06-23 | 102.95% | 0.12% |
| Full evaluation | 125% gross cap | 1534 | €14,835 | -€117,714 | 2022-11-11 | 125.00% | 0.16% |
| Full evaluation | Key-rate hedge | 1534 | €14,559 | -€60,213 | 2022-08-30 | 200.39% | 0.25% |
| COVID shock window | Unhedged | 47 | €270,497 | -€748,523 | 2020-03-13 | 0.00% | 0.00% |
| COVID shock window | 5Y DV01 hedge | 47 | €46,211 | -€97,967 | 2020-03-26 | 102.77% | 0.16% |
| COVID shock window | 125% gross cap | 47 | €17,754 | -€38,623 | 2020-03-26 | 125.00% | 0.20% |
| COVID shock window | Key-rate hedge | 47 | €20,521 | -€59,025 | 2020-03-20 | 200.18% | 0.31% |
| 2022 rates sell-off | Unhedged | 257 | €330,396 | -€825,127 | 2022-12-16 | 0.00% | 0.00% |
| 2022 rates sell-off | 5Y DV01 hedge | 257 | €95,206 | -€346,210 | 2022-06-23 | 102.90% | 0.22% |
| 2022 rates sell-off | 125% gross cap | 257 | €22,799 | -€117,714 | 2022-11-11 | 125.00% | 0.29% |
| 2022 rates sell-off | Key-rate hedge | 257 | €21,063 | -€60,213 | 2022-08-30 | 200.40% | 0.48% |

## What drove each strategy's worst day

| Hedge | Date | Actual P&L | Linear key-rate P&L | Nonlinear P&L | Within-bucket P&L |
|---|---|---:|---:|---:|---:|
| Unhedged | 2023-03-14 | -€1,099,673 | -€1,110,871 | €9,102 | €2,097 |
| 5Y DV01 hedge | 2022-06-23 | -€346,210 | -€342,596 | -€1,201 | -€2,413 |
| 125% gross cap | 2022-11-11 | -€117,714 | -€85,233 | €783 | -€33,265 |
| Key-rate hedge | 2022-08-30 | -€60,213 | €0 | €419 | -€60,632 |

Within-bucket P&L is the difference between full revaluation using all ten observed maturities and full revaluation using shocks interpolated from 2Y, 5Y and 10Y. The nonlinear term compares the interpolated revaluation with its linear estimate.

## VaR challenger

Both models forecast one-session 97.5% VaR and expected shortfall using the previous 250 observed curve changes applied to current exposures.

| Window | Hedge | Model | Breaches / expected | Longest streak | Peak breaches in 20 sessions | Mean quantile loss | Median VaR | Mean ES |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Full evaluation | Unhedged | Historical | 57 / 38.4 | 2 | 5 | €14,219 | €397,421 | €514,493 |
| Full evaluation | Unhedged | EWMA | 48 / 38.4 | 2 | 4 | €12,614 | €360,659 | €475,116 |
| Full evaluation | 5Y DV01 hedge | Historical | 57 / 38.4 | 2 | 7 | €4,273 | €110,919 | €150,713 |
| Full evaluation | 5Y DV01 hedge | EWMA | 62 / 38.4 | 2 | 5 | €3,832 | €87,954 | €121,042 |
| Full evaluation | 125% gross cap | Historical | 56 / 38.4 | 2 | 6 | €1,144 | €28,144 | €41,357 |
| Full evaluation | 125% gross cap | EWMA | 54 / 38.4 | 2 | 3 | €1,052 | €23,209 | €31,203 |
| Full evaluation | Key-rate hedge | Historical | 50 / 38.4 | 3 | 6 | €882 | €22,479 | €31,713 |
| Full evaluation | Key-rate hedge | EWMA | 36 / 38.4 | 1 | 2 | €768 | €23,907 | €30,592 |
| COVID shock window | Unhedged | Historical | 5 / 1.2 | 2 | 5 | €34,867 | €322,060 | €417,688 |
| COVID shock window | Unhedged | EWMA | 2 / 1.2 | 1 | 2 | €23,728 | €495,386 | €542,785 |
| COVID shock window | 5Y DV01 hedge | Historical | 3 / 1.2 | 1 | 2 | €2,860 | €74,481 | €92,106 |
| COVID shock window | 5Y DV01 hedge | EWMA | 4 / 1.2 | 1 | 2 | €2,653 | €83,917 | €94,354 |
| COVID shock window | 125% gross cap | Historical | 6 / 1.2 | 2 | 5 | €1,243 | €18,110 | €25,098 |
| COVID shock window | 125% gross cap | EWMA | 1 / 1.2 | 1 | 1 | €743 | €31,523 | €35,177 |
| COVID shock window | Key-rate hedge | Historical | 4 / 1.2 | 2 | 4 | €2,070 | €21,038 | €27,486 |
| COVID shock window | Key-rate hedge | EWMA | 2 / 1.2 | 1 | 2 | €1,343 | €35,787 | €39,706 |
| 2022 rates sell-off | Unhedged | Historical | 28 / 6.4 | 2 | 5 | €20,788 | €494,236 | €501,497 |
| 2022 rates sell-off | Unhedged | EWMA | 9 / 6.4 | 2 | 4 | €16,884 | €643,405 | €732,902 |
| 2022 rates sell-off | 5Y DV01 hedge | Historical | 22 / 6.4 | 2 | 7 | €8,112 | €160,539 | €181,715 |
| 2022 rates sell-off | 5Y DV01 hedge | EWMA | 11 / 6.4 | 2 | 3 | €6,746 | €185,157 | €207,337 |
| 2022 rates sell-off | 125% gross cap | Historical | 14 / 6.4 | 2 | 5 | €2,125 | €33,922 | €48,776 |
| 2022 rates sell-off | 125% gross cap | EWMA | 9 / 6.4 | 2 | 2 | €2,087 | €39,402 | €47,323 |
| 2022 rates sell-off | Key-rate hedge | Historical | 22 / 6.4 | 3 | 4 | €1,443 | €27,580 | €34,799 |
| 2022 rates sell-off | Key-rate hedge | EWMA | 9 / 6.4 | 1 | 2 | €1,150 | €37,997 | €45,403 |

Quantile loss compares forecast accuracy within a hedge strategy. Lower is better. The expected breach count is a calibration reference. Streak and rolling counts describe timing within the selected window.

Gross hedge and turnover are marked hedge-leg values relative to starting NAV. Turnover excludes the underlying barbell and the initial setup. Cash earns zero over the session. The study resets to constant maturity and excludes carry, roll-down, financing and transaction costs.
