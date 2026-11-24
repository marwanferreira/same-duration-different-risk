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

## Trading-cost sensitivity

Apply a flat charge to changes in hedge face amounts marked at as-of prices. Bps are per euro of gross hedge traded. The hedge allocations stay fixed across assumed charges. The opening position is treated as already held. Cash-bond rebalancing, carry, financing and roll-down are excluded.

| Period | Policy | Mean daily turnover / NAV | ES at 0 bp | ES at 2 bp | ES at 5 bp | ES at 10 bp |
|---|---|---:|---:|---:|---:|---:|
| Historical evaluation | Capped blend | 0.22% | €45,095 | €45,178 | €45,304 | €45,514 |
| Historical evaluation | ES · 8Y proxy only | 0.49% | €46,473 | €46,717 | €47,153 | €47,950 |
| Historical evaluation | ES · 10Y capped at 20% of NAV | 0.33% | €20,285 | €20,469 | €20,746 | €21,209 |
| Historical evaluation | ES · 10Y available | 0.20% | €404 | €495 | €679 | €1,079 |
| 2026 follow-up | Capped blend | 0.18% | €23,649 | €23,689 | €23,751 | €23,865 |
| 2026 follow-up | ES · 8Y proxy only | 0.27% | €24,647 | €25,044 | €25,639 | €26,632 |
| 2026 follow-up | ES · 10Y capped at 20% of NAV | 0.22% | €10,927 | €10,962 | €11,015 | €11,103 |
| 2026 follow-up | ES · 10Y available | 0.16% | €205 | €277 | €427 | €713 |

Source: ECB statistics. Positions, hedge availability and limits are illustrative.
