# Larkhall recurring-only forecast and backtest

**The recurring-only forecast beat the flat-balance baseline at 1 and 14 days on
average, but lost at 7 days (mean skill −29.47%). It beat the baseline at all three
horizons in the final holdout (7-day skill +36.33%).** No non-recurring daily
average was added.

## Data and method

- Input: `starter/data/bank_lines.jsonl`, filtered to 389 Larkhall GBP transactions
  from 2026-06-01 through 2026-11-30. The loader preserves the supplied IDs and
  source rows. The JSONL has no balances; with the configured opening balance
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
  The median daily amount repeats at the median gap rounded to whole days.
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
| 1 | Jun 01–Jul 26 | Jul 27–Aug 09 | 1,188.07 / 868.19 | 3,332.29 / 1,610.32 | 244.45 / 5,281.37 | −36.85% | −106.93% | +95.37% | 80.00% | 7 | — |
| 2 | Jun 15–Aug 09 | Aug 10–Aug 23 | 988.46 / 1,030.51 | 3,187.90 / 2,657.59 | 444.17 / 6,159.00 | +4.08% | −19.95% | +92.79% | 90.00% | 6 | — |
| 3 | Jun 29–Aug 23 | Aug 24–Sep 06 | 822.61 / 933.82 | 2,277.01 / 2,760.80 | 2,513.10 / 8,856.43 | +11.91% | +17.52% | +71.62% | 100.00% | 5 | — |
| 4 | Jul 13–Sep 06 | Sep 07–Sep 20 | 2,059.33 / 2,253.53 | 10,815.89 / 7,553.58 | 20,373.43 / 14,060.35 | +8.62% | −43.19% | −44.90% | 100.00% | 5 | — |
| 5 | Jul 27–Sep 20 | Sep 21–Oct 04 | 1,365.88 / 1,652.58 | 5,912.52 / 5,753.34 | 1,762.90 / 4,653.08 | +17.35% | −2.77% | +62.11% | 88.89% | 6 | — |
| 6 | Aug 10–Oct 04 | Oct 05–Oct 18 | 1,253.52 / 1,386.58 | 5,915.83 / 3,582.35 | 13,683.57 / 7,294.40 | +9.60% | −65.14% | −87.59% | 88.89% | 6 | — |
| 7 | Aug 24–Oct 18 | Oct 19–Nov 01 | 1,403.07 / 1,342.10 | 2,933.99 / 6,122.84 | 3,631.12 / 5,237.76 | −4.54% | +52.08% | +30.67% | 81.82% | 7 | — |
| 8 | Sep 07–Nov 01 | Nov 02–Nov 15 | 1,724.68 / 1,753.79 | 5,863.06 / 3,503.00 | 14,895.79 / 8,551.40 | +1.66% | −67.37% | −74.19% | 88.89% | 6 | — |
| **Mean** | | | **1,350.70 / 1,402.64** | **5,029.81 / 4,192.98** | **7,193.57 / 7,511.72** | **+1.48%** | **−29.47%** | **+18.24%** | **89.81%** | **6.00** | — |
| Std dev | | | 369.28 / 441.25 | 2,597.64 / 1,916.39 | 7,357.71 / 2,871.58 | 15.77 pp | 48.17 pp | 70.86 pp | 6.80 pp | 0.71 | — |
| **Holdout** | Sep 22–Nov 16 | Nov 17–Nov 30 | **845.27 / 1,054.31** | **4,056.75 / 6,371.95** | **3,666.26 / 9,173.45** | **+19.83%** | **+36.33%** | **+60.03%** | **100.00%** | **4** | — |

## 60-day forecast and what-if examples

From the reconstructed £16,418.96 closing balance on 2026-11-30, the 15 detected
recurring flows project a 2026-12-01 balance of £16,716.96 and a 2027-01-29 balance
of £18,492.15. The £15,248.78 buffer is half the average observed monthly
outflow. A delay shifts scheduled future dates without changing their amounts.

| Scenario | Minimum | First date at minimum | Days below buffer |
| --- | ---: | --- | ---: |
| Recurring-only, no adjustments | £10,599.18 | 2027-01-17 | 28 |
| Delay Stripe by 21 days | £5,254.50 | 2027-01-17 | 49 |
| Remove Stripe | −£1,871.74 | 2027-01-17 | 49 |
| One-off £2,500.00 outflow on 2026-12-15 | £8,099.18 | 2027-01-17 | 42 |

## Reproduce

```sh
python -m pytest -q
python -c 'from pprint import pprint; from src.backtest import run_backtest; pprint(run_backtest())'
python -c 'from src.plots import plot_backtest, plot_pattern; print(plot_backtest()); print(plot_pattern("stripe"))'
```

The charts are generated at `outputs/backtest.png` and `outputs/pattern_stripe.png`.
