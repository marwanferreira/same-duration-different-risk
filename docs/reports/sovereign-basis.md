# Sovereign basis risk

Source: ECB statistics. €100m simulated barbell discounted on the all-ratings curve, hedged at three nodes on the AAA curve. The basis is the all-ratings curve minus the AAA curve.

## Selected investigations

| Realized date | Unhedged P&L | Hedged P&L | Benchmark contribution | Basis contribution | Benchmark-only VaR | Joint VaR |
|---|---:|---:|---:|---:|---:|---:|
| 2026-10-02 | €288,969 | -€309,290 | -€841 | -€308,449 | €286 | €127,994 |
| 2022-12-15 | -€706,938 | -€258,389 | €184 | -€258,573 | €847 | €213,671 |
| 2020-03-09 | -€269,746 | -€838,511 | -€4,464 | -€834,047 | €210 | €235,913 |

## Next-session forecast validation

| Period | Model | Sessions | Exceptions | Expected exceptions | Back-to-back | Peak in 20 sessions | Coverage p | Independence p | Mean VaR | Mean quantile loss |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2020–2025 | Benchmark only | 1,534 | 712 | 38.4 | 312 | 17 | <0.001 | 0.068 | €426 | €27,135 |
| 2020–2025 | Benchmark + basis | 1,534 | 41 | 38.4 | 6 | 6 | 0.668 | <0.001 | €177,340 | €6,811 |
| 2020–2025 | Benchmark + basis, volatility-scaled | 1,534 | 40 | 38.4 | 1 | 5 | 0.789 | 0.965 | €161,705 | €6,030 |
| 2026 follow-up | Benchmark only | 228 | 127 | 5.7 | 63 | 14 | <0.001 | 0.062 | €337 | €24,436 |
| 2026 follow-up | Benchmark + basis | 228 | 12 | 5.7 | 1 | 6 | 0.020 | 0.652 | €106,356 | €6,127 |
| 2026 follow-up | Benchmark + basis, volatility-scaled | 228 | 10 | 5.7 | 1 | 6 | 0.099 | 0.443 | €146,637 | €5,569 |

The volatility-scaled model uses the same joint scenarios, rescaled by the ratio of today's EWMA volatility of the scenario P&L (decay 0.94, the value used for the Gaussian model, fixed in advance) to the volatility known before each scenario (Hull and White, 1998). Back-to-back counts exceptions on consecutive sessions; the peak is the most exceptions in any 20-session window of the period. Coverage p is Kupiec's proportion-of-failures test of the exception rate against 2.5%; independence p is Christoffersen's test that an exception does not change the chance of one on the next session. Small values reject the model. The 2026 sample is short, so both tests have little power there.

## 2026 exception concentration

The earliest 20-session window with the maximum joint VaR exception count ran from 2026-09-10 to 2026-10-07, with **6 exceptions**.
The interval was selected after scoring all full windows. The count describes where misses concentrated and carries no standalone significance claim.

The volatility-scaled joint model records **6 exceptions** in the same window: scaling by recent volatility does not remove this cluster. It began after a quiet spell, when the scaled VaR sat below the unscaled one, and the scaled model then rose faster once losses arrived.

## What the 2026 cluster was

| Realized date | Hedged P&L | Basis contribution | Joint VaR | Sessions since 2017 with a scenario loss at least as large |
|---|---:|---:|---:|---:|
| 2026-09-18 | -€91,381 | -€91,393 | €84,087 | 238 of 2,476 |
| 2026-09-23 | -€128,125 | -€128,433 | €91,385 | 140 of 2,479 |
| 2026-09-29 | -€137,224 | -€137,028 | €111,029 | 125 of 2,483 |
| 2026-10-01 | -€262,933 | -€263,350 | €113,858 | 31 of 2,485 |
| 2026-10-02 | -€309,290 | -€308,449 | €127,994 | 19 of 2,486 |
| 2026-10-07 | -€222,888 | -€223,482 | €132,030 | 45 of 2,489 |

The basis accounts for 100% of the loss on these sessions: the all-ratings curve widened against AAA while the AAA hedge held the benchmark. None of the losses was new to the history. Applied to the current book, between 19 and 238 earlier sessions produced a loss at least as large. The 250-session window contained too few of them: the standard deviation of daily basis P&L was €47,112 over the 250 sessions before the cluster and €124,090 inside it.

## How much history the joint model should see

The same joint scenarios with different windows, all fixed in advance and using only prior sessions. The stressed window is the 250-session window with the highest VaR for the current book, searched every 21 sessions back to 2017.

| Period | Window | Exceptions | Expected | Coverage p | Independence p | Mean VaR | Mean quantile loss |
|---|---|---:|---:|---:|---:|---:|---:|
| 2020–2025 | Previous 250 sessions | 41 | 38.4 | 0.668 | <0.001 | €177,340 | €6,811 |
| 2020–2025 | Previous 250, volatility-scaled | 40 | 38.4 | 0.789 | 0.965 | €161,705 | €6,030 |
| 2020–2025 | Every prior session since 2017 | 17 | 38.4 | <0.001 | <0.001 | €237,917 | €7,305 |
| 2020–2025 | Worst prior 250-session window | 6 | 38.4 | <0.001 | <0.001 | €338,994 | €9,338 |
| 2020–2025 | Every prior session, volatility-scaled | 39 | 38.4 | 0.916 | 0.994 | €166,221 | €5,929 |
| 2026 follow-up | Previous 250 sessions | 12 | 5.7 | 0.020 | 0.652 | €106,356 | €6,127 |
| 2026 follow-up | Previous 250, volatility-scaled | 10 | 5.7 | 0.099 | 0.443 | €146,637 | €5,569 |
| 2026 follow-up | Every prior session since 2017 | 5 | 5.7 | 0.762 | 0.084 | €197,732 | €6,106 |
| 2026 follow-up | Worst prior 250-session window | 0 | 5.7 | <0.001 | 1.000 | €337,581 | €8,330 |
| 2026 follow-up | Every prior session, volatility-scaled | 11 | 5.7 | 0.046 | 0.544 | €133,708 | €5,580 |

No single window passes everywhere. The full history would have caught 2026 at the right rate, but in 2020–2025 it had too few exceptions and its misses still came in runs, because it is slow to react; early in 2020 it also had only three years to draw on. The stressed window is a capital measure rather than a forecast: it almost never misses and costs two to three times the rolling VaR. Scaling the full history by volatility (filtered historical simulation in its usual form) is the best model in 2020–2025, yet in 2026 it misses as often as the 250-session window: rescaling every past move to today's calm volatility removes exactly the large old moves that made the unscaled history work. At a one-session horizon, nothing in recent volatility announced the September cluster.

## Is decay 0.94 a lucky choice?

The 250-session volatility-scaled model with other decays. The reported model was fixed at 0.94 before scoring; this table checks the conclusion does not hinge on it.

| Period | Decay | Exceptions | Expected | Coverage p | Independence p | Mean VaR |
|---|---:|---:|---:|---:|---:|---:|
| 2020–2025 | 0.90 | 41 | 38.4 | 0.668 | 0.923 | €160,973 |
| 2020–2025 | 0.94 | 40 | 38.4 | 0.789 | 0.965 | €161,705 |
| 2020–2025 | 0.97 | 40 | 38.4 | 0.789 | 0.105 | €164,483 |
| 2020–2025 | 0.99 | 40 | 38.4 | 0.789 | <0.001 | €182,596 |
| 2026 follow-up | 0.90 | 10 | 5.7 | 0.099 | 0.443 | €154,488 |
| 2026 follow-up | 0.94 | 10 | 5.7 | 0.099 | 0.443 | €146,637 |
| 2026 follow-up | 0.97 | 11 | 5.7 | 0.046 | 0.544 | €135,691 |
| 2026 follow-up | 0.99 | 13 | 5.7 | 0.008 | 0.764 | €124,362 |

Faster decays (0.90 and 0.94) remove the runs of misses in 2020–2025. Slower ones behave more like the unscaled window: the independence p-value falls to 0.11 at 0.97 and below 0.001 at 0.99. None of the decays clears the 2026 cluster.

The benchmark-only model holds the basis fixed. The joint model reuses date-matched benchmark and basis moves from the prior 250 observations. Both forecast the same next-session hedged P&L. The aggregate basis can reflect issuer mix, liquidity and credit effects. Holdings and hedges are hypothetical and exclude execution and financing costs.
