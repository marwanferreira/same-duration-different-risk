# Daily hedge repair validation

All policies use a 125% gross cap and target zero parallel DV01. Each hedge is fitted on the prior 250 changes and marked on the next observed ECB curve.

## Historical evaluation

2020-01-02 through 2025-12-31.

| Policy | Sessions | Realized 97.5% ES | Worst loss | Mean gross / NAV | ES change vs blend, 95% interval |
|---|---:|---:|---:|---:|---:|
| Capped blend | 1,534 | €45,095 | €117,714 | 125.00% | — |
| ES · 8Y proxy only | 1,534 | €46,473 | €115,809 | 125.00% | [-€393, €3,843] |
| ES · 10Y capped at 20% of NAV | 1,534 | €20,285 | €50,556 | 125.00% | [-€30,579, -€19,759] |
| ES · 10Y available | 1,534 | €404 | €1,036 | 104.58% | [-€54,350, -€36,249] |

## 2026 follow-up

2026-01-02 through 2026-11-20.

| Policy | Sessions | Realized 97.5% ES | Worst loss | Mean gross / NAV | ES change vs blend, 95% interval |
|---|---:|---:|---:|---:|---:|
| Capped blend | 228 | €23,649 | €30,707 | 125.00% | — |
| ES · 8Y proxy only | 228 | €24,647 | €27,404 | 125.00% | [-€780, €3,764] |
| ES · 10Y capped at 20% of NAV | 228 | €10,927 | €13,028 | 125.00% | [-€15,717, -€8,083] |
| ES · 10Y available | 228 | €205 | €331 | 104.95% | [-€27,406, -€13,962] |

Intervals resample paired 20-session blocks within each period, with 2,000 draws. Negative changes indicate lower ES. The later period has about six observations in its empirical tail and the interval is descriptive.

Source: ECB statistics. Positions, hedge availability and limits are illustrative. Returns exclude carry, financing, execution costs and roll-down.
