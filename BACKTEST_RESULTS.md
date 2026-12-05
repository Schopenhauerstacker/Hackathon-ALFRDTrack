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

Idle cash is enabled in the demo because the bank export establishes the
opening balance. The default `rolling_30d_max_outflow` buffer is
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

## Reproduce

```sh
python -m pytest -q
python -c 'from pprint import pprint; from src.backtest import run_backtest; pprint(run_backtest())'
python -c 'from pprint import pprint; from src.forecast import monthly_confirmation_questions; pprint(monthly_confirmation_questions())'
python -c 'from pprint import pprint; from src.forecast import cash_optimization; pprint(cash_optimization())'
python -c 'from src.plots import plot_backtest, plot_pattern; print(plot_backtest()); print(plot_pattern("stripe"))'
```

The charts are generated at `outputs/backtest.png` and `outputs/pattern_stripe.png`.
