# Task A engine results

The engine read 389 Larkhall lines from the starter JSONL (June–November 2026).

| Edge type | Count |
| --- | ---: |
| Duplicate | 0 |
| Price increase | 3 |
| Client drift | 5 |
| Pattern break | 14 |

All 26 weekly £45.00 Brixton Market Pitch payments followed the seven-day
schedule; none was flagged. Each edge's `source_tx_ids` comes from the bank feed,
and `stats.source_rows` maps each ID to its original file and row.

Profiles use the configured rolling window ending at the last known posting
before the observation being scored. Same-day lines in the same direction
are totaled for amount and cadence profiling; duplicate detection still compares
individual outflows. Price-increase amounts are annualized changes in cash
outflow, not proof of a unit-price change. A lone anomalous observation puts a
pattern on watch; a retirement requires corroboration.

All detectors use confidence `n / (n + 1) × strength / (strength + 1)`, where
`n` is the number of baseline transactions. Strength is the historical-to-pair
gap ratio for duplicates (using a one-day divisor for a same-day pair), the
effective amount z-score for price increases, the delay CUSUM for client drift,
and the maximum of the absolute z-score, CUSUM and recent watch-deviation count
for pattern breaks. Expected value is confidence times amount at stake.

## `python -m src.edges`

```text
price_increase | meridian green coffee | EV £36,765.45 | stake £61,852.90 | p=0.59
  Outflow on 2026-11-13 was £11377.44, versus a median of £6124.18.
  At the observed cadence, the 85.8% increase adds £61852.90 annually.
  Source IDs: lar-bank-202609-0035, lar-bank-202609-0037, lar-bank-202610-0027, lar-bank-202610-0028, lar-bank-202611-0027, lar-bank-202611-0028
price_increase | altiplano coffee traders | EV £12,984.84 | stake £23,499.04 | p=0.55
  Outflow on 2026-11-16 was £7785.17, versus a median of £5724.98.
  At the observed cadence, the 36.0% increase adds £23499.04 annually.
  Source IDs: lar-bank-202609-0043, lar-bank-202609-0044, lar-bank-202610-0035, lar-bank-202610-0036, lar-bank-202611-0037, lar-bank-202611-0038
pattern_break | meridian green coffee | EV £3,612.18 | stake £4,668.40 | p=0.77
  The payment on 2026-09-14 deviated by 28.72 effective standard deviations.
  The pattern retired after 1 recent watch deviations with CUSUM 29.48.
  The baseline was £4668.40 every 30 days.
  Source IDs: lar-bank-202606-0019, lar-bank-202606-0020, lar-bank-202607-0035, lar-bank-202607-0037, lar-bank-202608-0030, lar-bank-202608-0033, lar-bank-202609-0035, lar-bank-202609-0037
pattern_break | altiplano coffee traders | EV £2,169.35 | stake £2,774.54 | p=0.78
  The payment on 2026-09-17 deviated by 41.96 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 43.14.
  The baseline was £2774.54 every 32 days.
  Source IDs: lar-bank-202606-0025, lar-bank-202606-0026, lar-bank-202607-0045, lar-bank-202607-0047, lar-bank-202608-0037, lar-bank-202608-0040, lar-bank-202609-0043, lar-bank-202609-0044
pattern_break | stripe | EV £1,166.09 | stake £1,671.64 | p=0.70
  The payment on 2026-07-10 deviated by 2.82 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 6.81.
  The baseline was £1671.64 every 7 days.
  Source IDs: lar-bank-202606-0006, lar-bank-202606-0016, lar-bank-202606-0029, lar-bank-202606-0040, lar-bank-202607-0009, lar-bank-202607-0027
client_drift | pilgrim coffee house | EV £1,142.55 | stake £1,629.35 | p=0.70
  The receipt on 2026-09-18 arrived 24 days after the baseline schedule.
  The late-payment CUSUM reached 7.10; the typical receipt is £1629.35.
  Source IDs: lar-bank-202606-0037, lar-bank-202607-0003, lar-bank-202607-0043, lar-bank-202607-0062, lar-bank-202608-0041, lar-bank-202609-0002, lar-bank-202609-0045
pattern_break | pilgrim coffee house | EV £807.40 | stake £1,180.00 | p=0.68
  The payment on 2026-07-29 deviated by 6.39 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 10.40.
  The baseline was £1180.00 every 14 days.
  Source IDs: lar-bank-202606-0003, lar-bank-202606-0037, lar-bank-202607-0003, lar-bank-202607-0043, lar-bank-202607-0062
price_increase | dashline couriers | EV £798.36 | stake £1,277.50 | p=0.62
  Outflow on 2026-11-27 was £613.00, versus a median of £504.50.
  At the observed cadence, the 21.5% increase adds £1277.50 annually.
  Source IDs: lar-bank-202610-0016, lar-bank-202610-0017, lar-bank-202611-0019, lar-bank-202611-0020, lar-bank-202611-0063, lar-bank-202611-0064
client_drift | bramble & bean coffee | EV £790.61 | stake £1,115.40 | p=0.71
  The receipt on 2026-10-29 arrived 25 days after the baseline schedule.
  The late-payment CUSUM reached 17.21; the typical receipt is £1115.40.
  Source IDs: lar-bank-202608-0012, lar-bank-202608-0046, lar-bank-202609-0013, lar-bank-202609-0052, lar-bank-202610-0058
pattern_break | tulse hill roost | EV £685.90 | stake £948.40 | p=0.72
  The payment on 2026-08-24 deviated by 14.00 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 27.00.
  The baseline was £948.40 every 21 days.
  Source IDs: lar-bank-202606-0018, lar-bank-202607-0014, lar-bank-202607-0055, lar-bank-202608-0004, lar-bank-202608-0049
```
