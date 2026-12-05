# Larkhall recurring-only forecast and backtest

**The recurring-only forecast lost to the flat-balance baseline at all three
horizons on average (7-day mean skill −41.65%). It beat the baseline at all three
horizons in the final holdout (7-day skill +52.30%).** Recurring-only remains the
contract forecast; the daily-average variant below is a backtest comparison only.

## Data and method

- Input: `starter/data/bank_lines.jsonl`, filtered to 389 Larkhall GBP transactions
  from 2026-06-01 through 2026-11-30. The loader preserves the supplied IDs and
  source rows and strips trailing invoice references from counterparty names.
  The JSONL has no balances; with the configured opening balance
  unset, the balance is reconstructed from £0.00, so absolute balances and buffer
  comparisons are illustrative. A different constant opening balance changes
  the projected balance level, not the backtest errors.
- The existing config yields eight 56-day training / 14-day test folds stepped
  every 14 days, plus a separate final 14-day holdout. September onward is
  included; November 16 appears only in the holdout training window, not as a
  scored test day.
- A recurring counterparty must post nonzero net flows on at least three
  distinct dates. Same-day lines are netted; gaps must all be within three days
  of the median gap (the configured sharp-break multiplier × day sigma floor).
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
| 1 | Jun 01–Jul 26 | Jul 27–Aug 09 | 1,188.07 / 868.19 | 3,332.29 / 1,610.32 | 244.45 / 5,281.37 | −36.85% | −106.93% | +95.37% | 80.00% | 8 | — |
| 2 | Jun 15–Aug 09 | Aug 10–Aug 23 | 1,193.54 / 1,030.51 | 3,771.87 / 2,657.59 | 2,427.03 / 6,159.00 | −15.82% | −41.93% | +60.59% | 76.92% | 9 | — |
| 3 | Jun 29–Aug 23 | Aug 24–Sep 06 | 921.00 / 933.82 | 2,345.84 / 2,760.80 | 387.10 / 8,856.43 | +1.37% | +15.03% | +95.63% | 100.00% | 7 | — |
| 4 | Jul 13–Sep 06 | Sep 07–Sep 20 | 2,002.69 / 2,253.53 | 12,261.67 / 7,553.58 | 24,228.83 / 14,060.35 | +11.13% | −62.33% | −72.32% | 91.67% | 8 | — |
| 5 | Jul 27–Sep 20 | Sep 21–Oct 04 | 1,379.21 / 1,652.58 | 5,935.85 / 5,753.34 | 3,807.00 / 4,653.08 | +16.54% | −3.17% | +18.18% | 81.82% | 8 | — |
| 6 | Aug 10–Oct 04 | Oct 05–Oct 18 | 1,462.78 / 1,386.58 | 7,440.75 / 3,582.35 | 16,613.27 / 7,294.40 | −5.50% | −107.71% | −127.75% | 66.67% | 9 | — |
| 7 | Aug 24–Oct 18 | Oct 19–Nov 01 | 1,522.10 / 1,342.10 | 2,745.11 / 6,122.84 | 6,233.92 / 5,237.76 | −13.41% | +55.17% | −19.02% | 71.43% | 10 | — |
| 8 | Sep 07–Nov 01 | Nov 02–Nov 15 | 1,780.43 / 1,753.79 | 6,350.94 / 3,503.00 | 15,676.39 / 8,551.40 | −1.52% | −81.30% | −83.32% | 80.00% | 8 | — |
| **Mean** | | | **1,431.23 / 1,402.64** | **5,523.04 / 4,192.98** | **8,702.25 / 7,511.72** | **−5.51%** | **−41.65%** | **−4.08%** | **81.06%** | **8.38** | — |
| Std dev | | | 323.35 / 441.25 | 3,074.49 / 1,916.39 | 8,384.57 / 2,871.58 | 15.72 pp | 55.56 pp | 79.82 pp | 9.94 pp | 0.86 | — |
| **Holdout** | Sep 22–Nov 16 | Nov 17–Nov 30 | **1,002.94 / 1,054.31** | **3,039.53 / 6,371.95** | **190.74 / 9,173.45** | **+4.87%** | **+52.30%** | **+97.92%** | **75.00%** | **9** | — |

## Comparison only: recurring + non-recurring daily average

For each fold and the holdout, the comparison uses the same recurring schedule
as the contract forecast. It sums the signed training-window transactions from
counterparties **not** detected as recurring in that window, then divides by
all 56 training calendar days, including days without transactions. Transactions
from detected recurring counterparties are excluded from this average, even
when an off-cycle payment was excluded from fitting their cadence. The
comparison adds this constant net amount to each forecast day. Neither the
schedule nor the average uses test or holdout outcomes. Both variants are scored
at the same origins against the same flat-balance naive baseline.

The comparison reduced mean development MAE versus recurring-only at 7 and 14
days, but beat naive only at 14 days. It lost to both recurring-only and naive
at all three holdout horizons.

| Evaluation | Horizon | Recurring-only MAE (GBP) | Comparison MAE (GBP) | Naive MAE (GBP) | Recurring-only skill | Comparison skill |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Development mean | 1d | 1,431.23 | 1,555.69 | 1,402.64 | −5.51% | −14.83% |
| Development mean | 7d | 5,523.04 | 4,606.50 | 4,192.98 | −41.65% | −4.91% |
| Development mean | 14d | 8,702.25 | 6,822.15 | 7,511.72 | −4.08% | +13.85% |
| Development std dev | 1d | 323.35 | 349.89 | 441.25 | 15.72 pp | 17.14 pp |
| Development std dev | 7d | 3,074.49 | 2,755.55 | 1,916.39 | 55.56 pp | 14.96 pp |
| Development std dev | 14d | 8,384.57 | 5,509.40 | 2,871.58 | 79.82 pp | 37.61 pp |
| Holdout | 1d | 1,002.94 | 1,292.15 | 1,054.31 | +4.87% | −22.56% |
| Holdout | 7d | 3,039.53 | 8,494.96 | 6,371.95 | +52.30% | −33.32% |
| Holdout | 14d | 190.74 | 12,704.68 | 9,173.45 | +97.92% | −38.49% |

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

The recurring-only forecast supports **£0.00 investable** at an indicative
**4.50% annual rate**. The `backtest_mae_7d` buffer is **£11,046.08** (2 × the
development-fold mean 7-day MAE of £5,523.04, calculated before rounding).
Each rung also checks the current balance, so cash expected to arrive later
cannot fund a placement today. Larkhall's 7-day forecast minimum is £252.56
below the buffer, so placing nothing does not mean the buffer will be met.

| Rung | Forecast minimum | First date at minimum | Additional investable | Gain over rung |
| --- | ---: | --- | ---: | ---: |
| 90 days | −£7,804.69 | 2027-02-17 | £0.00 | £0.00 |
| 30 days only | £4,534.49 | 2026-12-17 | £0.00 | £0.00 |
| 7 days only | £10,793.52 | 2026-12-06 | £0.00 | £0.00 |

Total estimated gain over the rung terms is **£0.00**; the annualized
equivalent is **£0.00**. The `idle_cash` Edge has £0.00 at stake and £0.00
expected value. Its probability is the historical share of development folds
whose forecast minima were strictly above the buffer (8 of 8). That is not a
90-day confidence estimate: the backtest windows are 14 days, and the share
does not measure whether actual cash stayed above the buffer. The Edge cites
119 retained transaction IDs for recurring outflow patterns scheduled on or
before the forecast low points.

There is no verified opening balance in the supplied JSONL. If the historical
opening balance were £10,000.00 instead of being reconstructed from £0.00,
the same model would indicate £3,488.42 for 30 days and another £6,259.02 for
7 days, with no 90-day rung. That is £9,747.44 investable, £18.30 estimated
over the actual terms, or £438.63 annualized. This is a sensitivity example,
not a recommendation; verify the opening balance before relying on the ladder.

## Reproduce

```sh
python -m pytest -q
python -c 'from pprint import pprint; from src.backtest import run_backtest; pprint(run_backtest())'
python -c 'from pprint import pprint; from src.backtest import run_backtest_comparison; pprint(run_backtest_comparison())'
python -c 'from pprint import pprint; from src.forecast import cash_optimization; pprint(cash_optimization())'
python -c 'from src.plots import plot_backtest, plot_pattern; print(plot_backtest()); print(plot_pattern("stripe"))'
```

The charts are generated at `outputs/backtest.png` and `outputs/pattern_stripe.png`.
