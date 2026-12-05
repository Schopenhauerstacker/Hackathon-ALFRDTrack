# Task A engine results

The engine read 389 Larkhall lines from the starter JSONL (June–November 2026).

| Edge type | Count |
| --- | ---: |
| Duplicate | 0 |
| Price increase | 3 |
| Client drift | 3 |
| Pattern break | 1 |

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

### Larkhall source audit

The £100 floor applies before merging related pattern breaks into price or
client-drift alerts. Follow-up records, when present, must corroborate the same
pattern deviation or show that client payment intervals continued to run long.
All corroborating and merged source IDs are kept. Seven alerts survived the screen:

- Meridian Green and Altiplano: the November bank debits plus matching bank
  fees exceed their September/October daily medians. The feed does not prove unit prices rose.
- Dashline: two same-day debits total £613.00 on 27 November, versus £484.00
  and £525.00 in the prior two batches.
- Stripe: settlement amounts on 17 and 24 July stayed above the June baseline;
  deposits continued on the seven-day cadence.
- Pilgrim: two subsequent gaps were 17 and 23 days versus a nine-day baseline.
- Tulse Hill: two subsequent gaps were 24 and 19 days versus a ten-day baseline.
- Little Fern: two subsequent gaps were both 24 days versus a 15-day baseline.

```text
price_increase | meridian green coffee | EV £36,765.45 | stake £61,852.90 | p=0.59
  Outflow on 2026-11-13 was £11377.44, versus a median of £6124.18.
  At the observed cadence, the 85.8% increase adds £61852.90 annually.
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202609-0035, lar-bank-202609-0037, lar-bank-202610-0027, lar-bank-202610-0028, lar-bank-202611-0027, lar-bank-202611-0028, lar-bank-202606-0019, lar-bank-202606-0020, lar-bank-202607-0035, lar-bank-202607-0037, lar-bank-202608-0030, lar-bank-202608-0033
price_increase | altiplano coffee traders | EV £12,984.84 | stake £23,499.04 | p=0.55
  Outflow on 2026-11-16 was £7785.17, versus a median of £5724.98.
  At the observed cadence, the 36.0% increase adds £23499.04 annually.
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202609-0043, lar-bank-202609-0044, lar-bank-202610-0035, lar-bank-202610-0036, lar-bank-202611-0037, lar-bank-202611-0038, lar-bank-202606-0025, lar-bank-202606-0026, lar-bank-202607-0045, lar-bank-202607-0047, lar-bank-202608-0037, lar-bank-202608-0040
pattern_break | stripe | EV £1,166.09 | stake £1,671.64 | p=0.70
  The payment on 2026-07-10 deviated by 2.82 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 6.81.
  The baseline was £1671.64 every 7 days.
  Source IDs: lar-bank-202606-0006, lar-bank-202606-0016, lar-bank-202606-0029, lar-bank-202606-0040, lar-bank-202607-0009, lar-bank-202607-0027, lar-bank-202607-0040, lar-bank-202607-0052
client_drift | pilgrim coffee house | EV £1,142.55 | stake £1,629.35 | p=0.70
  The receipt on 2026-09-18 arrived 24 days after the baseline schedule.
  The late-payment CUSUM reached 7.10; the typical receipt is £1629.35.
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202606-0037, lar-bank-202607-0003, lar-bank-202607-0043, lar-bank-202607-0062, lar-bank-202608-0041, lar-bank-202609-0002, lar-bank-202609-0045, lar-bank-202610-0009, lar-bank-202610-0056, lar-bank-202606-0003
price_increase | dashline couriers | EV £798.36 | stake £1,277.50 | p=0.62
  Outflow on 2026-11-27 was £613.00, versus a median of £504.50.
  At the observed cadence, the 21.5% increase adds £1277.50 annually.
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202610-0016, lar-bank-202610-0017, lar-bank-202611-0019, lar-bank-202611-0020, lar-bank-202611-0063, lar-bank-202611-0064, lar-bank-202607-0024, lar-bank-202607-0025, lar-bank-202608-0023, lar-bank-202608-0024, lar-bank-202609-0026, lar-bank-202609-0027
client_drift | tulse hill roost | EV £663.52 | stake £979.65 | p=0.68
  The receipt on 2026-10-12 arrived 19 days after the baseline schedule.
  The late-payment CUSUM reached 5.52; the typical receipt is £979.65.
  Source IDs: lar-bank-202607-0055, lar-bank-202608-0004, lar-bank-202608-0049, lar-bank-202609-0012, lar-bank-202609-0056, lar-bank-202610-0021, lar-bank-202611-0010, lar-bank-202611-0052
client_drift | little fern | EV £560.78 | stake £917.80 | p=0.61
  The receipt on 2026-10-09 arrived 7 days after the baseline schedule.
  The late-payment CUSUM reached 4.40; the typical receipt is £917.80.
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202608-0003, lar-bank-202608-0044, lar-bank-202609-0010, lar-bank-202609-0046, lar-bank-202610-0015, lar-bank-202611-0004, lar-bank-202611-0055, lar-bank-202606-0014, lar-bank-202607-0008, lar-bank-202607-0044
```
