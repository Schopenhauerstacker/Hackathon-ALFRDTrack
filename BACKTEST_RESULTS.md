# Larkhall recurring-only forecast and backtest

**Accepting two monthly payments improved development 7-day MAE from £5,523.04
to £4,541.69; flat balance still led at £4,192.98.** The contract forecast
beat flat balance at 7 and 14 days on holdout but not at 1 day. Neither weekday
nor daily averages are used in the contract forecast.

## Data and method

- Input: `starter/data/bank_lines.jsonl`, filtered to 389 Larkhall GBP transactions
  from 2026-06-01 through 2026-11-30. The loader preserves the supplied IDs and
  source rows and strips trailing invoice references from counterparty names.
  The JSONL omits running balances, but the raw bank exports include them.
  `keane-keith-pack/worked-examples/larkhall/bank/2026-06.csv`, row 2
  (`lar-bank-202606-0002`, 2026-06-01), shows £2,160.66 after a £2,200.00
  debit. The balance before that debit was therefore £4,360.66, which is
  the configured `forecast.start_balance`. Reconciliation from that anchor
  matches all 389 running balances and the £20,779.62 close on 2026-11-30.
  The checked-in chart and 60-day what-if examples are from the earlier
  zero-opening-balance run. The new anchor adds £4,360.66 to balance levels;
  it does not change forecast errors or skill against flat balance.
- The existing config yields eight 56-day training / 14-day test folds stepped
  every 14 days, plus a separate final 14-day holdout. September onward is
  included; November 16 appears only in the holdout training window, not as a
  scored test day.
- Same-day lines are netted. Two distinct nonzero net-flow dates qualify
  as monthly when the flows have the same sign and are 25–35 calendar days
  apart, inclusive. The existing rule for at least three dates is unchanged:
  gaps must all be within three days of the median gap (the configured
  sharp-break multiplier × day sigma floor).
  If one off-cycle observation breaks the cadence, it can be excluded when the
  remaining dates have a stable cadence. If several exclusions fit, only a
  unique amount outlier can resolve the ambiguity. The retained median daily
  amount repeats at the retained median gap rounded to whole days.
- The schedule is fitted once using each training window. For horizon `h`,
  forecasts start at each known daily close from the training cutoff through
  `test_end - h` and add the fixed schedule's next `h` days of flows. The naive
  forecast keeps the same origin balance flat. Skill is `1 - model MAE / naive MAE`.
  The backtest chart shows the full path from each training cutoff, before any
  test-period closes are observed. Mean and population standard deviation
  summarize the eight development folds only.
- Flow hit rate is the share of predicted flows matching an actual flow for
  the same counterparty and direction within ±2 calendar days, with each actual
  flow used at most once. The Task A monitor was unavailable; retirement counts
  are null, not zero.

## Walk-forward results

MAE figures are in GBP; each cell gives **recurring-only / naive** MAE. All date
ranges are inclusive and in 2026.

| Fold | Train | Test | MAE 1d | MAE 7d | MAE 14d | Skill 1d | Skill 7d | Skill 14d | Flow hit ±2d | Patterns | Retired |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | Jun 01–Jul 26 | Jul 27–Aug 09 | 1,280.15 / 868.19 | 2,504.82 / 1,610.32 | 5,658.10 / 5,281.37 | −47.45% | −55.55% | −7.13% | 66.67% | 18 | — |
| 2 | Jun 15–Aug 09 | Aug 10–Aug 23 | 1,144.60 / 1,030.51 | 1,801.43 / 2,657.59 | 5,684.32 / 6,159.00 | −11.07% | +32.22% | +7.71% | 70.59% | 28 | — |
| 3 | Jun 29–Aug 23 | Aug 24–Sep 06 | 1,538.08 / 933.82 | 4,302.25 / 2,760.80 | 12,578.48 / 8,856.43 | −64.71% | −55.83% | −42.03% | 59.09% | 30 | — |
| 4 | Jul 13–Sep 06 | Sep 07–Sep 20 | 2,396.08 / 2,253.53 | 7,619.21 / 7,553.58 | 20,396.66 / 14,060.35 | −6.33% | −0.87% | −45.07% | 72.73% | 31 | — |
| 5 | Jul 27–Sep 20 | Sep 21–Oct 04 | 1,506.63 / 1,652.58 | 5,934.18 / 5,753.34 | 643.26 / 4,653.08 | +8.83% | −3.14% | +86.18% | 65.00% | 31 | — |
| 6 | Aug 10–Oct 04 | Oct 05–Oct 18 | 1,525.89 / 1,386.58 | 4,868.32 / 3,582.35 | 8,251.89 / 7,294.40 | −10.05% | −35.90% | −13.13% | 50.00% | 29 | — |
| 7 | Aug 24–Oct 18 | Oct 19–Nov 01 | 1,801.00 / 1,342.10 | 3,589.44 / 6,122.84 | 5,695.26 / 5,237.76 | −34.19% | +41.38% | −8.73% | 65.00% | 26 | — |
| 8 | Sep 07–Nov 01 | Nov 02–Nov 15 | 2,876.45 / 1,753.79 | 5,713.82 / 3,503.00 | 1,949.38 / 8,551.40 | −64.01% | −63.11% | +77.20% | 75.00% | 25 | — |
| **Mean** |  |  | **1,758.61 / 1,402.64** | **4,541.69 / 4,192.98** | **7,607.17 / 7,511.72** | **−28.62%** | **−17.60%** | **+6.88%** | **65.51%** | **27.25** | — |
| Std dev |  |  | 551.13 / 441.25 | 1,785.80 / 1,916.39 | 5,919.87 / 2,871.58 | 26.20 pp | 38.34 pp | 46.32 pp | 7.51 pp | 4.05 | — |
| **Holdout** | Sep 22–Nov 16 | Nov 17–Nov 30 | **1,058.88 / 1,054.31** | **4,142.68 / 6,371.95** | **3,681.19 / 9,173.45** | **−0.43%** | **+34.99%** | **+59.87%** | **77.78%** | **28** | — |

The forecast beat flat balance in **2 of 8** development folds at 7 days
(folds 2 and 7) and **3 of 8** at 14 days (folds 2, 5 and 8). Skill is
averaged across folds; positive mean skill does not necessarily imply a lower
mean MAE (as at 14 days). The holdout was scored only for the selected forecast
against flat balance, without tuning on the result.

## Comparison only: recurring + non-recurring daily average

For each development fold, the comparison uses the same recurring schedule
as the contract forecast. It sums the signed training-window transactions from
counterparties **not** detected as recurring in that window, then divides by
all 56 training calendar days, including days without transactions. Transactions
from detected recurring counterparties are excluded from this average, even
when an off-cycle payment was excluded from fitting their cadence. The
comparison adds this constant net amount to each forecast day. Neither the
schedule nor the average uses test or holdout outcomes. Both variants are scored
at the same origins against the same flat-balance naive baseline.

The comparison reduced mean development MAE versus recurring-only at 7 and 14
days, but beat naive only at 14 days. The final rerun did not score this
comparison on holdout, and it is not part of the contract forecast.

| Evaluation | Horizon | Recurring-only MAE (GBP) | Comparison MAE (GBP) | Naive MAE (GBP) | Recurring-only skill | Comparison skill |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Development mean | 1d | 1,758.61 | 1,760.09 | 1,402.64 | −28.62% | −28.51% |
| Development mean | 7d | 4,541.69 | 4,425.22 | 4,192.98 | −17.60% | −11.68% |
| Development mean | 14d | 7,607.17 | 5,721.87 | 7,511.72 | +6.88% | +36.45% |
| Development std dev | 1d | 551.13 | 547.94 | 441.25 | 26.20 pp | 24.17 pp |
| Development std dev | 7d | 1,785.80 | 1,949.51 | 1,916.39 | 38.34 pp | 32.56 pp |
| Development std dev | 14d | 5,919.87 | 6,552.35 | 2,871.58 | 46.32 pp | 47.78 pp |

## 60-day forecast and what-if examples

From the reconstructed £16,418.96 closing balance on 2026-11-30, the 20 detected
recurring flows project a 2026-12-01 balance of £16,716.96 and a 2027-01-29 balance
of £7,275.65. The £15,248.78 buffer is half the average observed monthly
outflow. A delay shifts scheduled future dates without changing their amounts.

| Scenario | Minimum | First date at minimum | Days below buffer |
| --- | ---: | --- | ---: |
| Recurring-only, no adjustments | −£1,258.07 | 2027-01-17 | 58 |
| Delay Stripe by 21 days | −£6,602.75 | 2027-01-17 | 59 |
| Remove Stripe | −£13,728.99 | 2027-01-17 | 59 |
| One-off £2,500.00 outflow on 2026-12-15 | −£3,758.07 | 2027-01-17 | 58 |

## Idle cash optimization

Idle cash is disabled by default following the six-month walk-forward
backtest below. When enabled, the default `rolling_30d_max_outflow` buffer is
**£13,046.27**, from **2026-09-26 through 2026-10-25**, inclusive. This was the
largest net outflow among 154 complete 30-calendar-day windows: 58 bank lines
in that window totalled £34,721.06 in debits and £21,674.79 in credits.
If there is not enough history for a complete window, the existing buffer rule
applies. The backtest-MAE buffer remains available as an opt-in rule.

The five largest debits in the worst window were:

| Date | Counterparty | Debit | Bank line ID |
| --- | --- | ---: | --- |
| 2026-10-19 | Altiplano Coffee Traders | £6,337.71 | `lar-bank-202610-0035` |
| 2026-10-07 | Bluebell Coffee Imports Ltd | £6,080.00 | `lar-bank-202610-0014` |
| 2026-10-15 | Meridian Green Coffee | £4,889.09 | `lar-bank-202610-0027` |
| 2026-10-05 | Thameside Card Services | £2,718.19 | `lar-bank-202610-0010` |
| 2026-10-01 | Stockwell Arches Ltd | £2,200.00 | `lar-bank-202610-0003` |

Each rung also checks today's balance so cash expected to arrive later cannot
fund a placement today. The indicative annual rate is **4.50%**.

| Rung | Forecast minimum | First date at minimum | Additional investable | Gain over rung |
| --- | ---: | --- | ---: | ---: |
| 90 days | −£3,444.03 | 2027-02-17 | £0.00 | £0.00 |
| 30 days only | £8,895.15 | 2026-12-17 | £0.00 | £0.00 |
| 7 days only | £15,154.18 | 2026-12-06 | £2,107.91 | £1.82 |

The estimated gain over the term is **£1.82**, or **£94.86** annualized.
The `idle_cash` Edge shows £94.86 at stake and £83.00 expected value, with 119
source transaction IDs. Its **87.5%** probability field is the share of
development folds (7 of 8) whose **forecast** minima stayed above the buffer.
That is neither a measure of actual cash levels nor evidence of 90-day safety.

## Accountant confirmation questions

On the full six-month Larkhall history, the forecast did not accept any
monthly pattern based on only two payments, so it produces **no live
questions**. The eight 56-day development training windows produced 151
question instances, covering 91 distinct questions. These are historical
examples, not the current accountant's queue.

<details>
<summary>All 91 development-fold questions</summary>

| Question | Development folds |
| --- | --- |
| £600.00 to Alderway Business Finance Ltd on 15 Jun 2026 and 15 Jul 2026. Is this a monthly payment? | 1, 2 |
| £2,737.19 to Altiplano Coffee Traders on 18 Jun 2026 and £2,811.89 on 20 Jul 2026. Is this a monthly payment? | 1, 2 |
| £3,200.00 to Bluebell Coffee Imports Ltd on 12 Jun 2026 and £3,360.00 on 8 Jul 2026. Is this a monthly payment? | 1 |
| £46.80 to Brixton Market Cafe Supplies on 9 Jun 2026 and 9 Jul 2026. Is this a monthly payment? | 1 |
| £1,090.00 from Larkspur Bakery & Coff on 10 Jun 2026 and £1,031.90 on 9 Jul 2026. Is this a monthly payment? | 1 |
| £4,631.41 to Meridian Green Coffee on 15 Jun 2026 and £4,705.40 on 15 Jul 2026. Is this a monthly payment? | 1, 2 |
| £68.40 to Petrol Station Clapham on 18 Jun 2026 and 18 Jul 2026. Is this a monthly payment? | 1, 2 |
| £38.50 to Royal Mail Post Office on 26 Jun 2026 and 26 Jul 2026. Is this a monthly payment? | 1, 2 |
| £2,200.00 to Stockwell Arches Ltd on 1 Jun 2026 and 1 Jul 2026. Is this a monthly payment? | 1 |
| £1,385.40 to Thameside Card Services on 5 Jun 2026 and £1,488.00 on 6 Jul 2026. Is this a monthly payment? | 1 |
| £1,841.44 to Ana Sousa Salary on 30 Jun 2026 and 31 Jul 2026. Is this a monthly payment? | 2, 3 |
| £3,360.00 to Bluebell Coffee Imports Ltd on 8 Jul 2026 and £3,480.00 on 7 Aug 2026. Is this a monthly payment? | 2, 3 |
| £228.00 to Brewline Equipment Ltd on 30 Jun 2026 and 30 Jul 2026. Is this a monthly payment? | 2, 3 |
| £46.80 to Brixton Market Cafe Supplies on 9 Jul 2026 and 9 Aug 2026. Is this a monthly payment? | 2, 3 |
| £2,787.12 from Halfmoon Coffee Bar on 25 Jun 2026 and £2,822.84 on 27 Jul 2026. Is this a monthly payment? | 2 |
| £1,985.44 to Joel Mensah Salary on 30 Jun 2026 and 31 Jul 2026. Is this a monthly payment? | 2, 3 |
| £456.00 to Keane & Keith on 1 Jul 2026 and 3 Aug 2026. Is this a monthly payment? | 2, 3 |
| £78.00 to Merton Hygiene Supplie on 6 Jul 2026 and 4 Aug 2026. Is this a monthly payment? | 2, 3 |
| £318.00 to Northfold Labels on 26 Jun 2026 and 27 Jul 2026. Is this a monthly payment? | 2 |
| £114.00 to Southbank Roaster Spar on 3 Jul 2026 and 3 Aug 2026. Is this a monthly payment? | 2, 3 |
| £2,200.00 to Stockwell Arches Ltd on 1 Jul 2026 and 3 Aug 2026. Is this a monthly payment? | 2, 3 |
| £8.50 to Thameside Bank on 30 Jun 2026 and 31 Jul 2026. Is this a monthly payment? | 2, 3 |
| £1,488.00 to Thameside Card Services on 6 Jul 2026 and 5 Aug 2026. Is this a monthly payment? | 2, 3 |
| £372.00 to Volt & Co on 1 Jul 2026 and 3 Aug 2026. Is this a monthly payment? | 2, 3 |
| £600.00 to Alderway Business Finance Ltd on 15 Jul 2026 and 17 Aug 2026. Is this a monthly payment? | 3, 4 |
| £2,811.89 to Altiplano Coffee Traders on 20 Jul 2026 and £2,895.72 on 17 Aug 2026. Is this a monthly payment? | 3, 4 |
| £857.20 from Brockwell Bench Coffee on 13 Jul 2026 and £690.80 on 10 Aug 2026. Is this a monthly payment? | 3, 4 |
| £801.60 from Clapham Common Pantry on 13 Jul 2026 and £933.40 on 11 Aug 2026. Is this a monthly payment? | 3, 4 |
| £449.00 to Dashline Couriers on 10 Jul 2026 and 10 Aug 2026. Is this a monthly payment? | 3 |
| £4,705.40 to Meridian Green Coffee on 15 Jul 2026 and £4,832.53 on 14 Aug 2026. Is this a monthly payment? | 3, 4 |
| £654.80 from Nunhead Steam Cafe on 9 Jul 2026 and £713.60 on 10 Aug 2026. Is this a monthly payment? | 3 |
| £761.70 from Peckham Rye Press on 16 Jul 2026 and £617.80 on 17 Aug 2026. Is this a monthly payment? | 3, 4 |
| £68.40 to Petrol Station Clapham on 18 Jul 2026 and 18 Aug 2026. Is this a monthly payment? | 3, 4 |
| £745.90 from Stockwell Stove Coffee on 14 Jul 2026 and £824.70 on 13 Aug 2026. Is this a monthly payment? | 3, 4 |
| £570.60 from Tooting Bec Espresso on 17 Jul 2026 and £715.90 on 17 Aug 2026. Is this a monthly payment? | 3, 4 |
| £1,841.44 to Ana Sousa Salary on 31 Jul 2026 and 28 Aug 2026. Is this a monthly payment? | 4, 5 |
| £228.00 to Brewline Equipment Ltd on 30 Jul 2026 and 1 Sep 2026. Is this a monthly payment? | 4 |
| £2,822.84 from Halfmoon Coffee Bar on 27 Jul 2026 and £2,867.41 on 24 Aug 2026. Is this a monthly payment? | 4, 5 |
| £696.80 from Herne Hill Kitchen on 15 Jul 2026 and £701.60 on 14 Aug 2026. Is this a monthly payment? | 4 |
| £673.12 to Hmrc on 22 Jul 2026 and 24 Aug 2026. Is this a monthly payment? | 4 |
| £1,985.44 to Joel Mensah Salary on 31 Jul 2026 and 28 Aug 2026. Is this a monthly payment? | 4, 5 |
| £456.00 to Keane & Keith on 3 Aug 2026 and 1 Sep 2026. Is this a monthly payment? | 4, 5 |
| £78.00 to Merton Hygiene Supplie on 4 Aug 2026 and 4 Sep 2026. Is this a monthly payment? | 4 |
| £318.00 to Northfold Labels on 27 Jul 2026 and 26 Aug 2026. Is this a monthly payment? | 4, 5 |
| £38.50 to Royal Mail Post Office on 26 Jul 2026 and 26 Aug 2026. Is this a monthly payment? | 4 |
| £114.00 to Southbank Roaster Spar on 3 Aug 2026 and 2 Sep 2026. Is this a monthly payment? | 4, 5 |
| £2,200.00 to Stockwell Arches Ltd on 3 Aug 2026 and 1 Sep 2026. Is this a monthly payment? | 4, 5 |
| £8.50 to Thameside Bank on 31 Jul 2026 and 28 Aug 2026. Is this a monthly payment? | 4, 5 |
| £372.00 to Volt & Co on 3 Aug 2026 and 1 Sep 2026. Is this a monthly payment? | 4, 5 |
| £600.00 to Alderway Business Finance Ltd on 17 Aug 2026 and 15 Sep 2026. Is this a monthly payment? | 5, 6 |
| £2,895.72 to Altiplano Coffee Traders on 17 Aug 2026 and £5,102.75 on 17 Sep 2026. Is this a monthly payment? | 5, 6 |
| £3,480.00 to Bluebell Coffee Imports Ltd on 7 Aug 2026 and £8,400.00 on 7 Sep 2026. Is this a monthly payment? | 5 |
| £690.80 from Brockwell Bench Coffee on 10 Aug 2026 and £780.60 on 10 Sep 2026. Is this a monthly payment? | 5 |
| £933.40 from Clapham Common Pantry on 11 Aug 2026 and £991.70 on 10 Sep 2026. Is this a monthly payment? | 5, 6 |
| £449.00 to Dashline Couriers on 10 Aug 2026 and 9 Sep 2026. Is this a monthly payment? | 5, 6 |
| £701.60 from Herne Hill Kitchen on 14 Aug 2026 and £815.90 on 14 Sep 2026. Is this a monthly payment? | 5, 6 |
| £4,832.53 to Meridian Green Coffee on 14 Aug 2026 and £7,349.77 on 14 Sep 2026. Is this a monthly payment? | 5, 6 |
| £713.60 from Nunhead Steam Cafe on 10 Aug 2026 and £808.40 on 8 Sep 2026. Is this a monthly payment? | 5, 6 |
| £617.80 from Peckham Rye Press on 17 Aug 2026 and £636.10 on 15 Sep 2026. Is this a monthly payment? | 5, 6 |
| £1,092.00 to Pressmark Packaging Ltd on 10 Aug 2026 and 9 Sep 2026. Is this a monthly payment? | 5, 6 |
| £824.70 from Stockwell Stove Coffee on 13 Aug 2026 and £696.80 on 14 Sep 2026. Is this a monthly payment? | 5, 6 |
| £1,488.00 to Thameside Card Services on 5 Aug 2026 and 7 Sep 2026. Is this a monthly payment? | 5 |
| £715.90 from Tooting Bec Espresso on 17 Aug 2026 and £782.70 on 15 Sep 2026. Is this a monthly payment? | 5 |
| £1,841.44 to Ana Sousa Salary on 28 Aug 2026 and 30 Sep 2026. Is this a monthly payment? | 6, 7 |
| £2,867.41 from Halfmoon Coffee Bar on 24 Aug 2026 and £2,864.27 on 24 Sep 2026. Is this a monthly payment? | 6, 7 |
| £673.12 to Hmrc on 24 Aug 2026 and 22 Sep 2026. Is this a monthly payment? | 6 |
| £1,985.44 to Joel Mensah Salary on 28 Aug 2026 and 30 Sep 2026. Is this a monthly payment? | 6, 7 |
| £456.00 to Keane & Keith on 1 Sep 2026 and 30 Sep 2026. Is this a monthly payment? | 6, 7 |
| £318.00 to Northfold Labels on 26 Aug 2026 and £324.00 on 24 Sep 2026. Is this a monthly payment? | 6, 7 |
| £38.50 to Royal Mail Post Office on 26 Aug 2026 and £42.50 on 25 Sep 2026. Is this a monthly payment? | 6, 7 |
| £2,200.00 to Stockwell Arches Ltd on 1 Sep 2026 and 1 Oct 2026. Is this a monthly payment? | 6, 7 |
| £8.50 to Thameside Bank on 28 Aug 2026 and 30 Sep 2026. Is this a monthly payment? | 6, 7 |
| £372.00 to Volt & Co on 1 Sep 2026 and £402.00 on 1 Oct 2026. Is this a monthly payment? | 6, 7 |
| £600.00 to Alderway Business Finance Ltd on 15 Sep 2026 and 15 Oct 2026. Is this a monthly payment? | 7, 8 |
| £8,400.00 to Bluebell Coffee Imports Ltd on 7 Sep 2026 and £6,080.00 on 7 Oct 2026. Is this a monthly payment? | 7, 8 |
| £449.00 to Dashline Couriers on 9 Sep 2026 and £484.00 on 9 Oct 2026. Is this a monthly payment? | 7, 8 |
| £7,349.77 to Meridian Green Coffee on 14 Sep 2026 and £4,898.59 on 15 Oct 2026. Is this a monthly payment? | 7, 8 |
| £1,092.00 to Pressmark Packaging Ltd on 9 Sep 2026 and 12 Oct 2026. Is this a monthly payment? | 7, 8 |
| £58.80 to Supplies Online on 4 Sep 2026 and £72.00 on 9 Oct 2026. Is this a monthly payment? | 7 |
| £1,488.00 to Thameside Card Services on 7 Sep 2026 and £2,718.19 on 5 Oct 2026. Is this a monthly payment? | 7, 8 |
| £5,102.75 to Altiplano Coffee Traders on 17 Sep 2026 and £6,347.21 on 19 Oct 2026. Is this a monthly payment? | 8 |
| £1,841.44 to Ana Sousa Salary on 30 Sep 2026 and 30 Oct 2026. Is this a monthly payment? | 8 |
| £2,864.27 from Halfmoon Coffee Bar on 24 Sep 2026 and £2,921.69 on 28 Oct 2026. Is this a monthly payment? | 8 |
| £1,985.44 to Joel Mensah Salary on 30 Sep 2026 and 30 Oct 2026. Is this a monthly payment? | 8 |
| £456.00 to Keane & Keith on 30 Sep 2026 and 30 Oct 2026. Is this a monthly payment? | 8 |
| £98.40 to Merton Hygiene Supplie on 18 Sep 2026 and £112.80 on 19 Oct 2026. Is this a monthly payment? | 8 |
| £324.00 to Northfold Labels on 24 Sep 2026 and £342.00 on 22 Oct 2026. Is this a monthly payment? | 8 |
| £636.10 from Peckham Rye Press on 15 Sep 2026 and £722.40 on 20 Oct 2026. Is this a monthly payment? | 8 |
| £162.00 to Southbank Roaster Spar on 23 Sep 2026 and £192.00 on 21 Oct 2026. Is this a monthly payment? | 8 |
| £2,200.00 to Stockwell Arches Ltd on 1 Oct 2026 and £180.00 on 30 Oct 2026. Is this a monthly payment? | 8 |
| £8.50 to Thameside Bank on 30 Sep 2026 and 30 Oct 2026. Is this a monthly payment? | 8 |

</details>

## Supplier payment timing

All 81 supplier bill PDFs and six UBL XML copies in the Larkhall `bills/`
folders contain due dates. The six XML files duplicate invoice IDs already
present as PDFs. Where both formats exist, the report uses the structured UBL
record. For `BCI-5512`, the UBL payable is £3,600.00 while the PDF says
£4,320.00; the bank debit is £3,600.00 and explicitly references `BCI-5512`.

The matcher first assigns debits that explicitly reference the invoice ID.
It then considers debits without a supplier invoice reference for unmatched
invoices. Both passes process invoices by date, then ID, and select the
earliest unused eligible debit on or after the invoice date with the same
normalized supplier, currency and amount to the penny. A debit referencing a
different invoice is not eligible for fallback. The report maps the bank's
truncated Merton Hygiene and Southbank Roaster supplier names to their full
names. It makes no FX conversions or split-payment assumptions; an unmatched
invoice is not necessarily unpaid. **Negative days mean early; positive days
mean late.** Averages exclude unmatched invoices. There are **65 matches**
and **16 unmatched invoices**.

| Supplier | Matched | Unmatched | Avg. days from due |
| --- | --- | --- | --- |
| Altiplano Coffee Traders | 0 | 6 | — |
| Bluebell Coffee Imports Ltd | 5 | 1 | +0.00 |
| Brewline Equipment Ltd | 6 | 1 | -0.50 |
| Dashline Couriers | 12 | 0 | +0.00 |
| Keane & Keith | 6 | 0 | +0.00 |
| Meridian Green Coffee | 0 | 6 | — |
| Merton Hygiene Supplies Ltd | 7 | 0 | +0.00 |
| Northfold Labels | 7 | 0 | -0.43 |
| Pressmark Packaging Ltd | 6 | 1 | -1.00 |
| Southbank Roaster Spares Ltd | 7 | 0 | +0.29 |
| Stockwell Arches Ltd | 4 | 0 | +0.00 |
| Volt & Co | 5 | 1 | +0.00 |

### Unmatched invoices

| Invoice ID | Supplier | Invoice date | Due date | Amount | Reason |
| --- | --- | --- | --- | --- | --- |
| [ACT-2026-0618](keane-keith-pack/worked-examples/larkhall/bills/altiplano_coffee_traders_ACT-2026-0618.pdf) | Altiplano Coffee Traders | 2026-06-18 | 2026-07-18 | USD 3,700.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [ACT-2026-0718](keane-keith-pack/worked-examples/larkhall/bills/altiplano_coffee_traders_ACT-2026-0718.pdf) | Altiplano Coffee Traders | 2026-07-18 | 2026-08-17 | USD 3,800.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [ACT-2026-0818](keane-keith-pack/worked-examples/larkhall/bills/altiplano_coffee_traders_ACT-2026-0818.pdf) | Altiplano Coffee Traders | 2026-08-18 | 2026-09-17 | USD 6,800.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [ACT-2026-0918](keane-keith-pack/clients/larkhall/bills/altiplano_coffee_traders_ACT-2026-0918.pdf) | Altiplano Coffee Traders | 2026-09-18 | 2026-10-18 | USD 8,400.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [ACT-2026-1016](keane-keith-pack/clients/larkhall/bills/altiplano_coffee_traders_ACT-2026-1016.pdf) | Altiplano Coffee Traders | 2026-10-16 | 2026-11-15 | USD 10,260.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [ACT-2026-1118](keane-keith-pack/clients/larkhall/bills/altiplano_coffee_traders_ACT-2026-1118.pdf) | Altiplano Coffee Traders | 2026-11-18 | 2026-12-18 | USD 4,752.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [BCI-5549](keane-keith-pack/clients/larkhall/bills/e-invoices/BCI-5549.xml) | Bluebell Coffee Imports Ltd | 2026-11-09 | 2026-12-09 | GBP 4,324.00 | No same-supplier debit in the same currency for the exact amount |
| [BE-4310](keane-keith-pack/clients/larkhall/bills/brewline_equipment_BE-4310.pdf) | Brewline Equipment Ltd | 2026-11-24 | 2026-12-08 | GBP 174.00 | No same-supplier debit in the same currency for the exact amount |
| [MGC-2026-0615](keane-keith-pack/worked-examples/larkhall/bills/meridian_green_coffee_MGC-2026-0615.pdf) | Meridian Green Coffee | 2026-06-15 | 2026-07-15 | USD 6,200.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [MGC-2026-0715](keane-keith-pack/worked-examples/larkhall/bills/meridian_green_coffee_MGC-2026-0715.pdf) | Meridian Green Coffee | 2026-07-15 | 2026-08-14 | USD 6,350.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [MGC-2026-0815](keane-keith-pack/worked-examples/larkhall/bills/meridian_green_coffee_MGC-2026-0815.pdf) | Meridian Green Coffee | 2026-08-15 | 2026-09-14 | USD 9,800.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [MGC-2026-0915](keane-keith-pack/clients/larkhall/bills/meridian_green_coffee_MGC-2026-0915.pdf) | Meridian Green Coffee | 2026-09-15 | 2026-10-15 | USD 6,480.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [MGC-2026-1014](keane-keith-pack/clients/larkhall/bills/meridian_green_coffee_MGC-2026-1014.pdf) | Meridian Green Coffee | 2026-10-14 | 2026-11-13 | USD 15,000.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [MGC-2026-1116](keane-keith-pack/clients/larkhall/bills/meridian_green_coffee_MGC-2026-1116.pdf) | Meridian Green Coffee | 2026-11-16 | 2026-12-16 | USD 8,200.00 | No GBP debit can be matched to a USD invoice without FX conversion |
| [PM-2026-1120](keane-keith-pack/clients/larkhall/bills/pressmark_packaging_PM-2026-1120.pdf) | Pressmark Packaging Ltd | 2026-11-20 | 2026-12-20 | GBP 504.00 | No same-supplier debit in the same currency for the exact amount |
| [VC-2026-11](keane-keith-pack/clients/larkhall/bills/volt_and_co_VC-2026-11.pdf) | Volt & Co | 2026-11-23 | 2026-12-01 | GBP 468.00 | No same-supplier debit in the same currency for the exact amount |

### Matched invoice-to-bank-line traces

<details>
<summary>All 65 matched payments</summary>

| Supplier | Invoice ID | Invoice date | Due date | Payment date | Days from due | Amount | Bank line ID and source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bluebell Coffee Imports Ltd | [BCI-5462](keane-keith-pack/worked-examples/larkhall/bills/e-invoices/BCI-5462.xml) | 2026-06-08 | 2026-07-08 | 2026-07-08 | 0 | GBP 3,360.00 | `lar-bank-202607-0020` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 20) |
| Bluebell Coffee Imports Ltd | [BCI-5472](keane-keith-pack/worked-examples/larkhall/bills/e-invoices/BCI-5472.xml) | 2026-07-08 | 2026-08-07 | 2026-08-07 | 0 | GBP 3,480.00 | `lar-bank-202608-0015` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 15) |
| Bluebell Coffee Imports Ltd | [BCI-5482](keane-keith-pack/worked-examples/larkhall/bills/e-invoices/BCI-5482.xml) | 2026-08-08 | 2026-09-07 | 2026-09-07 | 0 | GBP 8,400.00 | `lar-bank-202609-0020` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 20) |
| Bluebell Coffee Imports Ltd | [BCI-5478](keane-keith-pack/clients/larkhall/bills/e-invoices/BCI-5478.xml) | 2026-09-07 | 2026-10-07 | 2026-10-07 | 0 | GBP 6,080.00 | `lar-bank-202610-0014` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 14) |
| Bluebell Coffee Imports Ltd | [BCI-5512](keane-keith-pack/clients/larkhall/bills/e-invoices/BCI-5512.xml) | 2026-10-06 | 2026-11-05 | 2026-11-05 | 0 | GBP 3,600.00 | `lar-bank-202611-0011` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 11) |
| Brewline Equipment Ltd | [BE-3961](keane-keith-pack/worked-examples/larkhall/bills/brewline_equipment_BE-3961.pdf) | 2026-06-16 | 2026-06-30 | 2026-06-30 | 0 | GBP 228.00 | `lar-bank-202606-0044` ([2026-06.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-06.csv), row 44) |
| Brewline Equipment Ltd | [BE-3971](keane-keith-pack/worked-examples/larkhall/bills/brewline_equipment_BE-3971.pdf) | 2026-07-16 | 2026-07-30 | 2026-07-30 | 0 | GBP 228.00 | `lar-bank-202607-0063` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 63) |
| Brewline Equipment Ltd | [BE-3981](keane-keith-pack/worked-examples/larkhall/bills/brewline_equipment_BE-3981.pdf) | 2026-08-16 | 2026-09-01 | 2026-09-01 | 0 | GBP 228.00 | `lar-bank-202609-0005` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 5) |
| Brewline Equipment Ltd | [BE-4102](keane-keith-pack/clients/larkhall/bills/brewline_equipment_BE-4102.pdf) | 2026-09-15 | 2026-09-15 | 2026-09-15 | 0 | GBP 4,800.00 | `lar-bank-202609-0040` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 40) |
| Brewline Equipment Ltd | [BE-4198](keane-keith-pack/clients/larkhall/bills/brewline_equipment_BE-4198.pdf) | 2026-10-12 | 2026-10-26 | 2026-10-26 | 0 | GBP 288.00 | `lar-bank-202610-0052` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 52) |
| Brewline Equipment Ltd | [BE-4289](keane-keith-pack/clients/larkhall/bills/brewline_equipment_BE-4289.pdf) | 2026-11-16 | 2026-11-30 | 2026-11-27 | -3 | GBP 318.00 | `lar-bank-202611-0062` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 62) |
| Dashline Couriers | [DL-EXP-202606](keane-keith-pack/worked-examples/larkhall/bills/dashline_couriers_DL-EXP-202606.pdf) | 2026-06-26 | 2026-07-10 | 2026-07-10 | 0 | GBP 185.00 | `lar-bank-202607-0025` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 25) |
| Dashline Couriers | [DL-UK-202606](keane-keith-pack/worked-examples/larkhall/bills/dashline_couriers_DL-UK-202606.pdf) | 2026-06-26 | 2026-07-10 | 2026-07-10 | 0 | GBP 264.00 | `lar-bank-202607-0024` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 24) |
| Dashline Couriers | [DL-EXP-202607](keane-keith-pack/worked-examples/larkhall/bills/dashline_couriers_DL-EXP-202607.pdf) | 2026-07-26 | 2026-08-10 | 2026-08-10 | 0 | GBP 185.00 | `lar-bank-202608-0024` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 24) |
| Dashline Couriers | [DL-UK-202607](keane-keith-pack/worked-examples/larkhall/bills/dashline_couriers_DL-UK-202607.pdf) | 2026-07-26 | 2026-08-10 | 2026-08-10 | 0 | GBP 264.00 | `lar-bank-202608-0023` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 23) |
| Dashline Couriers | [DL-EXP-202608](keane-keith-pack/worked-examples/larkhall/bills/dashline_couriers_DL-EXP-202608.pdf) | 2026-08-26 | 2026-09-09 | 2026-09-09 | 0 | GBP 185.00 | `lar-bank-202609-0027` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 27) |
| Dashline Couriers | [DL-UK-202608](keane-keith-pack/worked-examples/larkhall/bills/dashline_couriers_DL-UK-202608.pdf) | 2026-08-26 | 2026-09-09 | 2026-09-09 | 0 | GBP 264.00 | `lar-bank-202609-0026` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 26) |
| Dashline Couriers | [DL-UK-202609](keane-keith-pack/clients/larkhall/bills/dashline_couriers_DL-UK-202609.pdf) | 2026-09-24 | 2026-10-09 | 2026-10-09 | 0 | GBP 294.00 | `lar-bank-202610-0016` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 16) |
| Dashline Couriers | [DL-EXP-202609](keane-keith-pack/clients/larkhall/bills/dashline_couriers_DL-EXP-202609.pdf) | 2026-09-26 | 2026-10-09 | 2026-10-09 | 0 | GBP 190.00 | `lar-bank-202610-0017` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 17) |
| Dashline Couriers | [DL-UK-202610](keane-keith-pack/clients/larkhall/bills/dashline_couriers_DL-UK-202610.pdf) | 2026-10-24 | 2026-11-09 | 2026-11-09 | 0 | GBP 330.00 | `lar-bank-202611-0019` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 19) |
| Dashline Couriers | [DL-EXP-202610](keane-keith-pack/clients/larkhall/bills/dashline_couriers_DL-EXP-202610.pdf) | 2026-10-26 | 2026-11-09 | 2026-11-09 | 0 | GBP 195.00 | `lar-bank-202611-0020` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 20) |
| Dashline Couriers | [DL-UK-202611](keane-keith-pack/clients/larkhall/bills/dashline_couriers_DL-UK-202611.pdf) | 2026-11-24 | 2026-11-27 | 2026-11-27 | 0 | GBP 408.00 | `lar-bank-202611-0063` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 63) |
| Dashline Couriers | [DL-EXP-202611](keane-keith-pack/clients/larkhall/bills/dashline_couriers_DL-EXP-202611.pdf) | 2026-11-26 | 2026-11-27 | 2026-11-27 | 0 | GBP 205.00 | `lar-bank-202611-0064` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 64) |
| Keane & Keith | [KK-2026-0601](keane-keith-pack/worked-examples/larkhall/bills/keane_keith_KK-2026-0601.pdf) | 2026-06-25 | 2026-07-01 | 2026-07-01 | 0 | GBP 456.00 | `lar-bank-202607-0005` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 5) |
| Keane & Keith | [KK-2026-0701](keane-keith-pack/worked-examples/larkhall/bills/keane_keith_KK-2026-0701.pdf) | 2026-07-25 | 2026-08-03 | 2026-08-03 | 0 | GBP 456.00 | `lar-bank-202608-0007` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 7) |
| Keane & Keith | [KK-2026-0801](keane-keith-pack/worked-examples/larkhall/bills/keane_keith_KK-2026-0801.pdf) | 2026-08-25 | 2026-09-01 | 2026-09-01 | 0 | GBP 456.00 | `lar-bank-202609-0006` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 6) |
| Keane & Keith | [KK-2026-0901](keane-keith-pack/clients/larkhall/bills/keane_keith_KK-2026-0901.pdf) | 2026-09-25 | 2026-09-30 | 2026-09-30 | 0 | GBP 456.00 | `lar-bank-202609-0069` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 69) |
| Keane & Keith | [KK-2026-1001](keane-keith-pack/clients/larkhall/bills/keane_keith_KK-2026-1001.pdf) | 2026-10-25 | 2026-10-30 | 2026-10-30 | 0 | GBP 456.00 | `lar-bank-202610-0062` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 62) |
| Keane & Keith | [KK-2026-1101](keane-keith-pack/clients/larkhall/bills/keane_keith_KK-2026-1101.pdf) | 2026-11-25 | 2026-11-30 | 2026-11-30 | 0 | GBP 456.00 | `lar-bank-202611-0073` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 73) |
| Merton Hygiene Supplies Ltd | [MHS-2026-06](keane-keith-pack/worked-examples/larkhall/bills/merton_hygiene_supplies_MHS-2026-06.pdf) | 2026-06-21 | 2026-07-06 | 2026-07-06 | 0 | GBP 78.00 | `lar-bank-202607-0016` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 16) |
| Merton Hygiene Supplies Ltd | [MHS-2026-07](keane-keith-pack/worked-examples/larkhall/bills/merton_hygiene_supplies_MHS-2026-07.pdf) | 2026-07-21 | 2026-08-04 | 2026-08-04 | 0 | GBP 78.00 | `lar-bank-202608-0010` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 10) |
| Merton Hygiene Supplies Ltd | [MHS-2026-08](keane-keith-pack/worked-examples/larkhall/bills/merton_hygiene_supplies_MHS-2026-08.pdf) | 2026-08-21 | 2026-09-04 | 2026-09-04 | 0 | GBP 78.00 | `lar-bank-202609-0014` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 14) |
| Merton Hygiene Supplies Ltd | [MHS-2026-091](keane-keith-pack/clients/larkhall/bills/merton_hygiene_supplies_MHS-2026-091.pdf) | 2026-09-04 | 2026-09-18 | 2026-09-18 | 0 | GBP 98.40 | `lar-bank-202609-0047` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 47) |
| Merton Hygiene Supplies Ltd | [MHS-2026-101](keane-keith-pack/clients/larkhall/bills/merton_hygiene_supplies_MHS-2026-101.pdf) | 2026-10-05 | 2026-10-19 | 2026-10-19 | 0 | GBP 112.80 | `lar-bank-202610-0037` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 37) |
| Merton Hygiene Supplies Ltd | [MHS-2026-111](keane-keith-pack/clients/larkhall/bills/merton_hygiene_supplies_MHS-2026-111.pdf) | 2026-11-02 | 2026-11-16 | 2026-11-16 | 0 | GBP 105.60 | `lar-bank-202611-0039` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 39) |
| Merton Hygiene Supplies Ltd | [MHS-2026-112](keane-keith-pack/clients/larkhall/bills/merton_hygiene_supplies_MHS-2026-112.pdf) | 2026-11-18 | 2026-11-27 | 2026-11-27 | 0 | GBP 115.20 | `lar-bank-202611-0065` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 65) |
| Northfold Labels | [NF-8764](keane-keith-pack/worked-examples/larkhall/bills/northfold_labels_NF-8764.pdf) | 2026-06-12 | 2026-06-26 | 2026-06-26 | 0 | GBP 318.00 | `lar-bank-202606-0038` ([2026-06.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-06.csv), row 38) |
| Northfold Labels | [NF-8774](keane-keith-pack/worked-examples/larkhall/bills/northfold_labels_NF-8774.pdf) | 2026-07-12 | 2026-07-26 | 2026-07-27 | +1 | GBP 318.00 | `lar-bank-202607-0059` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 59) |
| Northfold Labels | [NF-8784](keane-keith-pack/worked-examples/larkhall/bills/northfold_labels_NF-8784.pdf) | 2026-08-12 | 2026-08-26 | 2026-08-26 | 0 | GBP 318.00 | `lar-bank-202608-0056` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 56) |
| Northfold Labels | [NF-8812](keane-keith-pack/clients/larkhall/bills/northfold_labels_NF-8812.pdf) | 2026-09-10 | 2026-09-24 | 2026-09-24 | 0 | GBP 324.00 | `lar-bank-202609-0060` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 60) |
| Northfold Labels | [NF-8841](keane-keith-pack/clients/larkhall/bills/northfold_labels_NF-8841.pdf) | 2026-10-08 | 2026-10-22 | 2026-10-22 | 0 | GBP 342.00 | `lar-bank-202610-0045` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 45) |
| Northfold Labels | [NF-8865](keane-keith-pack/clients/larkhall/bills/northfold_labels_NF-8865.pdf) | 2026-10-26 | 2026-11-09 | 2026-11-09 | 0 | GBP 372.00 | `lar-bank-202611-0018` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 18) |
| Northfold Labels | [NF-8892](keane-keith-pack/clients/larkhall/bills/northfold_labels_NF-8892.pdf) | 2026-11-17 | 2026-12-01 | 2026-11-27 | -4 | GBP 330.00 | `lar-bank-202611-0061` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 61) |
| Pressmark Packaging Ltd | [PM-2026-0610](keane-keith-pack/worked-examples/larkhall/bills/pressmark_packaging_PM-2026-0610.pdf) | 2026-06-10 | 2026-07-10 | 2026-07-02 | -8 | GBP 1,092.00 | `lar-bank-202607-0007` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 7) |
| Pressmark Packaging Ltd | [PM-2026-0710](keane-keith-pack/worked-examples/larkhall/bills/pressmark_packaging_PM-2026-0710.pdf) | 2026-07-10 | 2026-08-09 | 2026-08-10 | +1 | GBP 1,092.00 | `lar-bank-202608-0022` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 22) |
| Pressmark Packaging Ltd | [PM-2026-0810](keane-keith-pack/worked-examples/larkhall/bills/pressmark_packaging_PM-2026-0810.pdf) | 2026-08-10 | 2026-09-09 | 2026-09-09 | 0 | GBP 1,092.00 | `lar-bank-202609-0025` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 25) |
| Pressmark Packaging Ltd | [PM-2026-0912](keane-keith-pack/clients/larkhall/bills/pressmark_packaging_PM-2026-0912.pdf) | 2026-09-11 | 2026-10-11 | 2026-10-12 | +1 | GBP 1,092.00 | `lar-bank-202610-0022` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 22) |
| Pressmark Packaging Ltd | [PM-2026-1018](keane-keith-pack/clients/larkhall/bills/pressmark_packaging_PM-2026-1018.pdf) | 2026-10-14 | 2026-11-13 | 2026-11-13 | 0 | GBP 1,284.00 | `lar-bank-202611-0029` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 29) |
| Pressmark Packaging Ltd | [PM-2026-1104](keane-keith-pack/clients/larkhall/bills/pressmark_packaging_PM-2026-1104.pdf) | 2026-11-04 | 2026-11-18 | 2026-11-18 | 0 | GBP 849.60 | `lar-bank-202611-0045` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 45) |
| Southbank Roaster Spares Ltd | [SRS-2026-06](keane-keith-pack/worked-examples/larkhall/bills/southbank_roaster_spares_SRS-2026-06.pdf) | 2026-06-19 | 2026-07-03 | 2026-07-03 | 0 | GBP 114.00 | `lar-bank-202607-0011` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 11) |
| Southbank Roaster Spares Ltd | [SRS-2026-07](keane-keith-pack/worked-examples/larkhall/bills/southbank_roaster_spares_SRS-2026-07.pdf) | 2026-07-19 | 2026-08-03 | 2026-08-03 | 0 | GBP 114.00 | `lar-bank-202608-0006` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 6) |
| Southbank Roaster Spares Ltd | [SRS-2026-08](keane-keith-pack/worked-examples/larkhall/bills/southbank_roaster_spares_SRS-2026-08.pdf) | 2026-08-19 | 2026-09-02 | 2026-09-02 | 0 | GBP 114.00 | `lar-bank-202609-0011` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 11) |
| Southbank Roaster Spares Ltd | [SRS-2026-091](keane-keith-pack/clients/larkhall/bills/southbank_roaster_spares_SRS-2026-091.pdf) | 2026-09-09 | 2026-09-23 | 2026-09-23 | 0 | GBP 162.00 | `lar-bank-202609-0058` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 58) |
| Southbank Roaster Spares Ltd | [SRS-2026-101](keane-keith-pack/clients/larkhall/bills/southbank_roaster_spares_SRS-2026-101.pdf) | 2026-10-07 | 2026-10-21 | 2026-10-21 | 0 | GBP 192.00 | `lar-bank-202610-0043` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 43) |
| Southbank Roaster Spares Ltd | [SRS-2026-111](keane-keith-pack/clients/larkhall/bills/southbank_roaster_spares_SRS-2026-111.pdf) | 2026-11-03 | 2026-11-17 | 2026-11-17 | 0 | GBP 138.00 | `lar-bank-202611-0043` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 43) |
| Southbank Roaster Spares Ltd | [SRS-2026-112](keane-keith-pack/clients/larkhall/bills/southbank_roaster_spares_SRS-2026-112.pdf) | 2026-11-21 | 2026-11-28 | 2026-11-30 | +2 | GBP 168.00 | `lar-bank-202611-0072` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 72) |
| Stockwell Arches Ltd | [SA-RENT-202609](keane-keith-pack/clients/larkhall/bills/stockwell_arches_SA-RENT-202609.pdf) | 2026-09-01 | 2026-09-01 | 2026-09-01 | 0 | GBP 2,200.00 | `lar-bank-202609-0009` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 9) |
| Stockwell Arches Ltd | [SA-RENT-202610](keane-keith-pack/clients/larkhall/bills/stockwell_arches_SA-RENT-202610.pdf) | 2026-10-01 | 2026-10-01 | 2026-10-01 | 0 | GBP 2,200.00 | `lar-bank-202610-0003` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 3) |
| Stockwell Arches Ltd | [SA-MAINT-202610](keane-keith-pack/clients/larkhall/bills/stockwell_arches_SA-MAINT-202610.pdf) | 2026-10-19 | 2026-10-30 | 2026-10-30 | 0 | GBP 180.00 | `lar-bank-202610-0063` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 63) |
| Stockwell Arches Ltd | [SA-RENT-202611](keane-keith-pack/clients/larkhall/bills/stockwell_arches_SA-RENT-202611.pdf) | 2026-11-01 | 2026-11-02 | 2026-11-02 | 0 | GBP 2,200.00 | `lar-bank-202611-0006` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 6) |
| Volt & Co | [VC-2026-06](keane-keith-pack/worked-examples/larkhall/bills/volt_and_co_VC-2026-06.pdf) | 2026-06-22 | 2026-07-01 | 2026-07-01 | 0 | GBP 372.00 | `lar-bank-202607-0004` ([2026-07.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-07.csv), row 4) |
| Volt & Co | [VC-2026-07](keane-keith-pack/worked-examples/larkhall/bills/volt_and_co_VC-2026-07.pdf) | 2026-07-22 | 2026-08-03 | 2026-08-03 | 0 | GBP 372.00 | `lar-bank-202608-0005` ([2026-08.csv](keane-keith-pack/worked-examples/larkhall/bank/2026-08.csv), row 5) |
| Volt & Co | [VC-2026-08](keane-keith-pack/worked-examples/larkhall/bills/volt_and_co_VC-2026-08.pdf) | 2026-08-22 | 2026-09-01 | 2026-09-01 | 0 | GBP 372.00 | `lar-bank-202609-0004` ([2026-09.csv](keane-keith-pack/clients/larkhall/bank/2026-09.csv), row 4) |
| Volt & Co | [VC-2026-09](keane-keith-pack/clients/larkhall/bills/volt_and_co_VC-2026-09.pdf) | 2026-09-23 | 2026-10-01 | 2026-10-01 | 0 | GBP 402.00 | `lar-bank-202610-0002` ([2026-10.csv](keane-keith-pack/clients/larkhall/bank/2026-10.csv), row 2) |
| Volt & Co | [VC-2026-10](keane-keith-pack/clients/larkhall/bills/volt_and_co_VC-2026-10.pdf) | 2026-10-23 | 2026-11-02 | 2026-11-02 | 0 | GBP 438.00 | `lar-bank-202611-0005` ([2026-11.csv](keane-keith-pack/clients/larkhall/bank/2026-11.csv), row 5) |

</details>

Run `python -c 'from pprint import pprint; from src.forecast import supplier_payment_timing; pprint(supplier_payment_timing())'` to regenerate the results.

## Walk-forward idle cash backtest

The first decision was at the **30 June 2026 close**, the 30th calendar day
counting 1 June. Decisions recur every seven days. Each placement locks cash
from the next day through the seventh day, inclusive. Only complete lockups
within the bank export are scored. On the main schedule, the last decision
was 17 November (lockup through 24 November); a 24 November decision would
not mature until 1 December, beyond the observed data.

At each decision the simulation uses only bank lines dated on or before that
day. The buffer is the largest nonnegative net outflow from any complete
30-day window observed so far, with no-transaction dates filled with zero.
The unchanged recurring model is fitted to that history and projected for
the next seven days. The placement is the lower of the decision-day close
and forecast minimum, less the buffer and floored at zero. Actual available
cash is the bank close minus the locked principal; interest is paid at
maturity and not compounded into later decisions. Interest is gross at the
4.50% placeholder rate (principal × 0.045 × 7 / 365), without fees or
overdraft costs. Totals are rounded after summing unrounded term interest.

**Main schedule (Tuesday): £275.43 gross interest, 21 decisions, 20 positive
placements averaging £15,957.51.** Cash would have dipped below zero in
**6 of 20** funded lockups and below the contemporaneous buffer in **11 of
20**, including those six. No uninvested bank close was negative. On one
funded lockup (10 November) the actual close would have breached the buffer
even without a placement; the one non-placement (17 November) also
experienced a buffer breach. Do not treat the gross interest as a realizable
net gain or the rule as safe.

### Main schedule: all decisions

| Decision | Buffer | Invested | Interest | Min. actual close | Min. cash available | Low date |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-06-30 | £0.00 | £8,017.43 | £6.92 | £6,622.23 | −£1,395.20 | 2026-07-01 |
| 2026-07-07 | £0.00 | £11,507.29 | £9.93 | £8,147.29 | −£3,360.00 | 2026-07-08 |
| 2026-07-14 | £0.00 | £13,258.13 | £11.44 | £8,649.53 | −£4,608.60 | 2026-07-15 |
| 2026-07-21 | £0.00 | £12,180.24 | £10.51 | £13,495.42 | £1,315.18 | 2026-07-22 |
| 2026-07-28 | £0.00 | £18,227.14 | £15.73 | £21,400.05 | £3,172.91 | 2026-08-03 |
| 2026-08-04 | £0.00 | £19,509.23 | £16.84 | £20,459.09 | £949.86 | 2026-08-09 |
| 2026-08-11 | £0.00 | £19,798.98 | £17.09 | £20,082.23 | £283.25 | 2026-08-17 |
| 2026-08-18 | £0.00 | £22,112.53 | £19.08 | £22,887.13 | £774.60 | 2026-08-19 |
| 2026-08-25 | £0.00 | £29,797.86 | £25.72 | £30,078.71 | £280.85 | 2026-08-29 |
| 2026-09-01 | £0.00 | £28,439.28 | £24.54 | £28,239.42 | −£199.86 | 2026-09-07 |
| 2026-09-08 | £0.00 | £26,663.60 | £23.01 | £22,438.62 | −£4,224.98 | 2026-09-15 |
| 2026-09-15 | £0.00 | £19,626.73 | £16.94 | £17,335.87 | −£2,290.86 | 2026-09-17 |
| 2026-09-22 | £5,248.92 | £18,557.89 | £16.02 | £25,524.01 | £6,966.12 | 2026-09-23 |
| 2026-09-29 | £5,248.92 | £22,144.31 | £19.11 | £23,693.29 | £1,548.98 | 2026-10-01 |
| 2026-10-06 | £9,881.50 | £16,751.52 | £14.46 | £20,553.02 | £3,801.50 | 2026-10-07 |
| 2026-10-13 | £9,881.50 | £7,970.28 | £6.88 | £14,156.13 | £6,185.85 | 2026-10-19 |
| 2026-10-20 | £9,881.50 | £5,308.03 | £4.58 | £15,357.01 | £10,048.98 | 2026-10-22 |
| 2026-10-27 | £13,046.27 | £1,979.29 | £1.71 | £24,010.61 | £22,031.32 | 2026-10-31 |
| 2026-11-03 | £13,046.27 | £7,801.80 | £6.73 | £19,944.82 | £12,143.02 | 2026-11-05 |
| 2026-11-10 | £13,046.27 | £9,498.69 | £8.20 | £11,606.17 | £2,107.48 | 2026-11-16 |
| 2026-11-17 | £13,046.27 | £0.00 | £0.00 | £11,474.07 | £11,474.07 | 2026-11-18 |

### Main schedule: every cash or buffer shortfall

Debits shown are all bank withdrawals from the day after the decision
through the first lowest close in the lockup. Credits are included in the
minimum balances above but are not listed as drivers of the shortfall.
Ranges include both endpoints. A zero breach is also a buffer breach;
the non-placement breach is shown separately in the counts.

<details>
<summary>All 12 shortfall windows and driving bank lines</summary>

| Decision | Below zero dates | Below buffer dates | Debits through first lowest close (date, counterparty, amount, bank line ID) |
| --- | --- | --- | --- |
| 2026-06-30 | 2026-07-01–2026-07-02 | 2026-07-01–2026-07-02 | 2026-07-01 Stockwell Arches Ltd −£2,200.00 `lar-bank-202607-0002`<br>2026-07-01 Volt & Co −£372.00 `lar-bank-202607-0004`<br>2026-07-01 Keane & Keith −£456.00 `lar-bank-202607-0005` |
| 2026-07-07 | 2026-07-08–2026-07-12 | 2026-07-08–2026-07-12 | 2026-07-08 Bluebell Coffee Imports Ltd −£3,360.00 `lar-bank-202607-0020` |
| 2026-07-14 | 2026-07-15–2026-07-21 | 2026-07-15–2026-07-21 | 2026-07-15 Meridian Green Coffee −£4,695.90 `lar-bank-202607-0035`<br>2026-07-15 Alderway Business Finance Ltd −£600.00 `lar-bank-202607-0036`<br>2026-07-15 Meridian Green Coffee −£9.50 `lar-bank-202607-0037` |
| 2026-09-01 | 2026-09-07 | 2026-09-07 | 2026-09-02 Southbank Roaster Spar −£114.00 `lar-bank-202609-0011`<br>2026-09-04 Merton Hygiene Supplie −£78.00 `lar-bank-202609-0014`<br>2026-09-04 Supplies Online −£58.80 `lar-bank-202609-0015`<br>2026-09-05 Brixton Market Pitch −£45.00 `lar-bank-202609-0017`<br>2026-09-07 Bluebell Coffee Imports Ltd −£8,400.00 `lar-bank-202609-0020`<br>2026-09-07 Thameside Card Services −£1,488.00 `lar-bank-202609-0021` |
| 2026-09-08 | 2026-09-14–2026-09-15 | 2026-09-14–2026-09-15 | 2026-09-09 Pressmark Packaging Ltd −£1,092.00 `lar-bank-202609-0025`<br>2026-09-09 Dashline Couriers −£264.00 `lar-bank-202609-0026`<br>2026-09-09 Dashline Couriers −£185.00 `lar-bank-202609-0027`<br>2026-09-11 Brixton Ice & Dairy −£44.00 `lar-bank-202609-0030`<br>2026-09-12 Brixton Market Pitch −£45.00 `lar-bank-202609-0032`<br>2026-09-14 Meridian Green Coffee −£7,340.27 `lar-bank-202609-0035`<br>2026-09-14 Meridian Green Coffee −£9.50 `lar-bank-202609-0037`<br>2026-09-15 Brewline Equipment Ltd −£4,800.00 `lar-bank-202609-0040`<br>2026-09-15 Alderway Business Finance Ltd −£600.00 `lar-bank-202609-0041` |
| 2026-09-15 | 2026-09-17 | 2026-09-17 | 2026-09-17 Altiplano Coffee Traders −£5,093.25 `lar-bank-202609-0043`<br>2026-09-17 Altiplano Coffee Traders −£9.50 `lar-bank-202609-0044` |
| 2026-09-29 | — | 2026-10-01–2026-10-06 | 2026-09-30 Keane & Keith −£456.00 `lar-bank-202609-0069`<br>2026-09-30 Joel Mensah Salary −£1,985.44 `lar-bank-202609-0070`<br>2026-09-30 Ana Sousa Salary −£1,841.44 `lar-bank-202609-0071`<br>2026-09-30 Thameside Bank −£8.50 `lar-bank-202609-0072`<br>2026-10-01 Volt & Co −£402.00 `lar-bank-202610-0002`<br>2026-10-01 Stockwell Arches Ltd −£2,200.00 `lar-bank-202610-0003`<br>2026-10-01 Harbourside Insurance −£1,800.00 `lar-bank-202610-0004` |
| 2026-10-06 | — | 2026-10-07–2026-10-13 | 2026-10-07 Bluebell Coffee Imports Ltd −£6,080.00 `lar-bank-202610-0014` |
| 2026-10-13 | — | 2026-10-15, 2026-10-19–2026-10-20 | 2026-10-15 Meridian Green Coffee −£4,889.09 `lar-bank-202610-0027`<br>2026-10-15 Meridian Green Coffee −£9.50 `lar-bank-202610-0028`<br>2026-10-15 Alderway Business Finance Ltd −£600.00 `lar-bank-202610-0029`<br>2026-10-17 Brixton Ice & Dairy −£39.00 `lar-bank-202610-0031`<br>2026-10-17 Brixton Market Pitch −£45.00 `lar-bank-202610-0032`<br>2026-10-19 Altiplano Coffee Traders −£6,337.71 `lar-bank-202610-0035`<br>2026-10-19 Altiplano Coffee Traders −£9.50 `lar-bank-202610-0036`<br>2026-10-19 Merton Hygiene Supplie −£112.80 `lar-bank-202610-0037`<br>2026-10-19 D Okonjo Ref Thanks −£400.00 `lar-bank-202610-0038` |
| 2026-11-03 | — | 2026-11-05 | 2026-11-05 Bluebell Coffee Imports Ltd −£3,600.00 `lar-bank-202611-0011`<br>2026-11-05 Thameside Card Services −£3,185.19 `lar-bank-202611-0012` |
| 2026-11-10 | — | 2026-11-13–2026-11-17 | 2026-11-12 Brixton Ice & Dairy −£52.00 `lar-bank-202611-0025`<br>2026-11-13 Meridian Green Coffee −£11,367.94 `lar-bank-202611-0027`<br>2026-11-13 Meridian Green Coffee −£9.50 `lar-bank-202611-0028`<br>2026-11-13 Pressmark Packaging Ltd −£1,284.00 `lar-bank-202611-0029`<br>2026-11-14 Cash Withdrawal −£300.00 `lar-bank-202611-0031`<br>2026-11-14 Brixton Market Pitch −£45.00 `lar-bank-202611-0032`<br>2026-11-16 Altiplano Coffee Traders −£7,775.67 `lar-bank-202611-0037`<br>2026-11-16 Altiplano Coffee Traders −£9.50 `lar-bank-202611-0038`<br>2026-11-16 Merton Hygiene Supplie −£105.60 `lar-bank-202611-0039`<br>2026-11-16 Alderway Business Finance Ltd −£600.00 `lar-bank-202611-0040` |
| 2026-11-17 (no placement) | — | 2026-11-18–2026-11-19 | 2026-11-18 Pressmark Packaging Ltd −£849.60 `lar-bank-202611-0045` |

</details>

### Weekday sensitivity

The same rules were rerun at offsets of zero through six days after
30 June. Counts are lockups/decisions, not individual breach days. No
zero-placement window fell below zero on any schedule. Monday had the
fewest funded shortfalls in this sample but still produced three negative
balances; the weekday comparison does not validate a safer policy.

| Weekday | First decision | Decisions | Invested > £0 | Interest | Below zero while invested | Below buffer while invested | Below buffer with no investment |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tuesday | 2026-06-30 | 21 | 20 | £275.43 | 6 | 11 | 1 |
| Wednesday | 2026-07-01 | 21 | 20 | £270.59 | 5 | 10 | 1 |
| Thursday | 2026-07-02 | 21 | 20 | £258.74 | 6 | 12 | 0 |
| Friday | 2026-07-03 | 21 | 21 | £265.89 | 7 | 15 | 0 |
| Saturday | 2026-07-04 | 21 | 21 | £264.42 | 6 | 13 | 0 |
| Sunday | 2026-07-05 | 21 | 21 | £265.45 | 5 | 13 | 0 |
| Monday | 2026-07-06 | 21 | 19 | £259.87 | 3 | 8 | 1 |

Reproduce: `python -c 'from pprint import pprint; from src.backtest import backtest_idle_cash; [pprint(backtest_idle_cash(i)) for i in range(7)]'`.

## Reproduce

```sh
python -m pytest -q
python -c 'from pprint import pprint; from src.backtest import run_backtest; pprint(run_backtest())'
python -c 'from pprint import pprint; from src.forecast import monthly_confirmation_questions; pprint(monthly_confirmation_questions())'
python -c 'from pprint import pprint; from src.forecast import cash_optimization; pprint(cash_optimization())'
python -c 'from src.plots import plot_backtest, plot_pattern; print(plot_backtest()); print(plot_pattern("stripe"))'
```

To reproduce the historical idle cash ladder above, set
`cash_optimization.enabled: true` before running the `cash_optimization()`
command; leave it off for the demo.

The charts are generated at `outputs/backtest.png` and `outputs/pattern_stripe.png`.
