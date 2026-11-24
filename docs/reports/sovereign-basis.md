# Sovereign basis risk

Source: ECB statistics. €100m simulated barbell discounted on the all-ratings curve, hedged at three nodes on the AAA curve. The basis is the all-ratings curve minus the AAA curve.

## Selected investigations

| Realized date | Unhedged P&L | Hedged P&L | Benchmark contribution | Basis contribution | Benchmark-only VaR | Joint VaR |
|---|---:|---:|---:|---:|---:|---:|
| 2026-10-02 | €288,969 | -€309,290 | -€841 | -€308,449 | €286 | €127,994 |
| 2022-12-15 | -€706,938 | -€258,389 | €184 | -€258,573 | €847 | €213,671 |
| 2020-03-09 | -€269,746 | -€838,511 | -€4,464 | -€834,047 | €210 | €235,913 |

## Next-session forecast validation

| Period | Model | Sessions | Exceptions | Expected exceptions | Mean quantile loss |
|---|---|---:|---:|---:|---:|
| 2020–2025 | Benchmark only | 1,534 | 712 | 38.4 | €27,135 |
| 2020–2025 | Benchmark + basis | 1,534 | 41 | 38.4 | €6,811 |
| 2026 follow-up | Benchmark only | 228 | 127 | 5.7 | €24,436 |
| 2026 follow-up | Benchmark + basis | 228 | 12 | 5.7 | €6,127 |

## 2026 exception concentration

The earliest 20-session window with the maximum joint VaR exception count ran from 2026-09-10 to 2026-10-07, with **6 exceptions**.
The interval was selected after scoring all full windows. The count describes where misses concentrated and carries no standalone significance claim.

The benchmark-only model holds the basis fixed. The joint model reuses date-matched benchmark and basis moves from the prior 250 observations. Both forecast the same next-session hedged P&L. The aggregate basis can reflect issuer mix, liquidity and credit effects. Holdings and hedges are hypothetical and exclude execution and financing costs.
