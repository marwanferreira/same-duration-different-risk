# Curve risk review

Base curve 2022-09-22. Starting NAV €100,000,000 per portfolio.
Source: ECB statistics. Bond cash flows and stress scenarios are hypothetical.

## Exposures

| Portfolio | Parallel DV01 | Effective duration | Effective convexity | 2Y DV01 | 5Y DV01 | 10Y DV01 |
|---|---:|---:|---:|---:|---:|---:|
| Bullet | €47,861 | 4.786 | 23.51 | €1,340 | €46,521 | €0 |
| Barbell | €47,861 | 4.786 | 36.91 | €12,460 | €1,929 | €33,472 |

Both portfolios short €93,720,560 face of the 4.00% five-year hedge bond. Initial short proceeds are €102,962,023.

## Key-rate DV01 after the hedge

| Portfolio | 2Y DV01 | 5Y DV01 | 10Y DV01 |
|---|---:|---:|---:|
| Bullet | -€928 | €928 | €0 |
| Barbell | €10,193 | -€43,665 | €33,472 |

## Scenario P&L

| Scenario | 2Y / 5Y / 10Y shock | Portfolio | Unhedged | Hedge | Hedged | Hedged key-rate estimate |
|---|---:|---|---:|---:|---:|---:|
| Parallel +50 bp | +50.0 / +50.0 / +50.0 bp | Bullet | -€2,363,909 | €2,364,271 | €362 | €0 |
| Parallel +50 bp | +50.0 / +50.0 / +50.0 bp | Barbell | -€2,347,623 | €2,364,271 | €16,648 | €0 |
| Steepener | -40.0 / +0.0 / +75.0 bp | Bullet | €53,766 | -€90,992 | -€37,227 | -€37,100 |
| Steepener | -40.0 / +0.0 / +75.0 bp | Barbell | -€1,919,865 | -€90,992 | -€2,010,858 | -€2,102,660 |
| Flattener | +75.0 / +0.0 / -40.0 bp | Bullet | -€99,830 | €168,952 | €69,121 | €69,563 |
| Flattener | +75.0 / +0.0 / -40.0 bp | Barbell | €437,878 | €168,952 | €606,830 | €574,387 |
| ECB curve replay | +13.9 / +17.7 / +19.0 bp | Bullet | -€838,140 | €834,499 | -€3,641 | — |
| ECB curve replay | +13.9 / +17.7 / +19.0 bp | Barbell | -€837,206 | €834,499 | -€2,707 | — |

The replay uses the full observed 1Y–10Y curve on 2022-09-27. The table shows the three key tenor moves for context.

## Reverse stress

With 2Y and 5Y unchanged, a **+15.05 bp** 10Y bump produces a €500,000 loss on the hedged barbell (0.50% of starting NAV).
