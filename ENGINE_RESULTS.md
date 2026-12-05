# Task A engine results

The engine read 389 Larkhall lines from the starter JSONL (June–November 2026).

| Edge type | Count |
| --- | ---: |
| Duplicate | 0 |
| Price increase | 3 |
| Client drift | 3 |
| Pattern break | 6 |
| Combined drift | 1 |
| Cash-chain risk | 0 |

All 26 weekly £45.00 Brixton Market Pitch payments followed the seven-day
schedule; none was flagged. Each edge's `source_tx_ids` comes from the bank feed,
and `stats.source_rows` maps each ID to its original source location.

Profiles use the configured rolling window ending at the last known posting
before the observation being scored. Same-day lines in the same direction
are totaled for amount and cadence profiling; duplicate detection still compares
individual outflows. Price-increase amounts are annualized changes in cash
outflow, not proof of a unit-price change. A lone anomalous observation puts a
pattern on watch; a retirement requires corroboration.

## Walk-forward probability calibration

Starting at the configured 56-day training span, the engine advances the end
of the expanding training prefix by 14 days. It records each distinct alert at
the first cutoff where the detector flags it, without seeing future transactions.
Subsequent observations in each outcome window run up to the greater of 14 days
or two estimated payment intervals, clipped to the end of the dataset. The final
partial fold counts whenever it contains an observable outcome. Tests of
persistence use the first two later postings when available. An alert without an
observable outcome is excluded; the absence of a scheduled payment can itself be
observed once its grace period has elapsed.

A later amount above the original threshold confirms a price increase; longer
payment intervals confirm late-client drift; continuation in the flagged
direction (or continued absence) confirms a pattern break. A later close pair of
similar outflows confirms recurrence of a suspected duplicate. These are
persistence labels, not human-confirmed judgments. For each detector,
probability is confirmed/evaluated on this client (0.00 when no alert was
evaluable); expected value is probability times stake.

| Detector | Confirmed / evaluated | Probability |
| --- | ---: | ---: |
| Duplicate | 0 / 0 | 0.00 |
| Price increase | 4 / 5 | 0.80 |
| Client drift | 3 / 4 | 0.75 |
| Pattern break | 9 / 14 | 0.64 |
| Combined drift | 0 / 0 | 0.00 |
| Cash-chain risk | 0 / 0 | 0.00 |

### Larkhall source audit

The £100 floor applies before merging related pattern breaks into price or
client-drift alerts, and only overlapping episodes of the same kind are merged.
Follow-up records must corroborate the same pattern deviation or show that
client payment intervals continued to run long. Timing breaks are checked against
the original schedule, and a recovered deviation re-arms monitoring. This run
has 13 alerts, above the original target of eight; unrelated episodes are no longer
merged to reach the target. All corroborating and merged source IDs are kept:

- Meridian Green and Altiplano: the November bank debits plus matching bank
  fees exceed their September/October daily medians. The feed does not prove unit prices rose.
- Dashline: two same-day debits total £613.00 on 27 November, versus £484.00
  and £525.00 in the prior two batches.
- Stripe: settlement amounts on 17 and 24 July stayed above the June baseline;
  deposits continued on the seven-day cadence.
- Pilgrim: its July increase in receipt size and September late payments are
  separate signals. Two subsequent gaps after the drift alert were 17 and 23
  days versus a nine-day baseline.
- Tulse Hill: two subsequent gaps were 24 and 19 days versus a ten-day baseline.
- Little Fern: two subsequent gaps were both 24 days versus a 15-day baseline.

## Combined drift

The amount z-score compares the latest daily total against the baseline amount.
Delay compares its date against the scheduled date; frequency compares the mean
of the last three gaps with the baseline median gap. The monitor weights their
absolute z-scores equally. It flags when the sum exceeds 5 and no component
exceeds 3. Holdout confirmation means that the combined score stays above 5.
Altiplano's 16 November outflow was higher and arrived on a faster cadence
than its baseline. No combined alert had an evaluable Larkhall holdout.

## Cash-chain risk

Candidate links require at least three one-to-one matches, with an outflow
following the inflow within seven days. The lag's standard deviation must be
at most one day, and matches must cover at least 80% of both series over their
overlapping history. The expected outflow date is the modeled inflow due date
plus the median lag. Only unpaid upcoming or recently overdue outflows are
flagged, and the lead receipt must be late or still missing. A later payment
outside the predicted due-date tolerance, or continued absence beyond it,
confirms the alert in a holdout. Timing is evidence of association, not proof
that one payment funds the other. No Larkhall link met these criteria while its
lead receipt was at risk.

## `python -m src.edges` (top 10)

```text
price_increase | meridian green coffee | EV £49,482.32 | stake £61,852.90 | p=0.80
  Outflow on 2026-11-13 was £11377.44, versus a median of £6124.18.
  At the observed cadence, the 85.8% increase adds £61852.90 annually.
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202609-0035, lar-bank-202609-0037, lar-bank-202610-0027, lar-bank-202610-0028, lar-bank-202611-0027, lar-bank-202611-0028, lar-bank-202606-0019, lar-bank-202606-0020, lar-bank-202607-0035, lar-bank-202607-0037, lar-bank-202608-0030, lar-bank-202608-0033
price_increase | altiplano coffee traders | EV £18,799.23 | stake £23,499.04 | p=0.80
  Outflow on 2026-11-16 was £7785.17, versus a median of £5724.98.
  At the observed cadence, the 36.0% increase adds £23499.04 annually.
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202609-0043, lar-bank-202609-0044, lar-bank-202610-0035, lar-bank-202610-0036, lar-bank-202611-0037, lar-bank-202611-0038, lar-bank-202606-0025, lar-bank-202606-0026, lar-bank-202607-0045, lar-bank-202607-0047, lar-bank-202608-0037, lar-bank-202608-0040
client_drift | pilgrim coffee house | EV £1,222.01 | stake £1,629.35 | p=0.75
  The receipt on 2026-09-18 arrived 24 days after the baseline schedule.
  The late-payment CUSUM reached 7.10; the typical receipt is £1629.35.
  Source IDs: lar-bank-202606-0037, lar-bank-202607-0003, lar-bank-202607-0043, lar-bank-202607-0062, lar-bank-202608-0041, lar-bank-202609-0002, lar-bank-202609-0045, lar-bank-202610-0009, lar-bank-202610-0056
pattern_break | stripe | EV £1,074.63 | stake £1,671.64 | p=0.64
  The payment on 2026-07-10 deviated by 2.82 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 6.81.
  The baseline was £1671.64 every 7 days.
  Source IDs: lar-bank-202606-0006, lar-bank-202606-0016, lar-bank-202606-0029, lar-bank-202606-0040, lar-bank-202607-0009, lar-bank-202607-0027, lar-bank-202607-0040, lar-bank-202607-0052
price_increase | dashline couriers | EV £1,022.00 | stake £1,277.50 | p=0.80
  Outflow on 2026-11-27 was £613.00, versus a median of £504.50.
  At the observed cadence, the 21.5% increase adds £1277.50 annually.
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202610-0016, lar-bank-202610-0017, lar-bank-202611-0019, lar-bank-202611-0020, lar-bank-202611-0063, lar-bank-202611-0064, lar-bank-202607-0024, lar-bank-202607-0025, lar-bank-202608-0023, lar-bank-202608-0024, lar-bank-202609-0026, lar-bank-202609-0027
pattern_break | pilgrim coffee house | EV £758.57 | stake £1,180.00 | p=0.64
  The payment on 2026-07-29 deviated by 6.39 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 10.40.
  The baseline was £1180.00 every 14 days.
  Source IDs: lar-bank-202606-0003, lar-bank-202606-0037, lar-bank-202607-0003, lar-bank-202607-0043, lar-bank-202607-0062, lar-bank-202608-0041, lar-bank-202609-0002
client_drift | tulse hill roost | EV £734.74 | stake £979.65 | p=0.75
  The receipt on 2026-10-12 arrived 19 days after the baseline schedule.
  The late-payment CUSUM reached 5.52; the typical receipt is £979.65.
  Source IDs: lar-bank-202607-0055, lar-bank-202608-0004, lar-bank-202608-0049, lar-bank-202609-0012, lar-bank-202609-0056, lar-bank-202610-0021, lar-bank-202611-0010, lar-bank-202611-0052
client_drift | little fern | EV £688.35 | stake £917.80 | p=0.75
  The receipt on 2026-10-09 arrived 7 days after the baseline schedule.
  The late-payment CUSUM reached 4.40; the typical receipt is £917.80.
  Source IDs: lar-bank-202608-0003, lar-bank-202608-0044, lar-bank-202609-0010, lar-bank-202609-0046, lar-bank-202610-0015, lar-bank-202611-0004, lar-bank-202611-0055
pattern_break | tulse hill roost | EV £609.69 | stake £948.40 | p=0.64
  The payment on 2026-08-24 deviated by 14.00 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 27.00.
  The baseline was £948.40 every 21 days.
  Source IDs: lar-bank-202606-0018, lar-bank-202607-0014, lar-bank-202607-0055, lar-bank-202608-0004, lar-bank-202608-0049, lar-bank-202609-0012, lar-bank-202609-0056
pattern_break | little fern | EV £565.71 | stake £880.00 | p=0.64
  The payment on 2026-08-19 deviated by 5.40 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 7.77.
  The baseline was £880.00 every 19 days.
  Source IDs: lar-bank-202606-0014, lar-bank-202607-0008, lar-bank-202607-0044, lar-bank-202608-0003, lar-bank-202608-0044, lar-bank-202609-0010, lar-bank-202609-0046
```

### Remaining Larkhall alerts

| Edge | Counterparty | Stake | Probability | Source IDs |
| --- | --- | ---: | ---: | --- |
| pattern_break | camberwell corner cafe | £850.00 | 64.29% | `lar-bank-202606-0024`, `lar-bank-202607-0015`, `lar-bank-202607-0056`, `lar-bank-202608-0013`, `lar-bank-202608-0055`, `lar-bank-202609-0018`, `lar-bank-202609-0061` |
| pattern_break | hmrc | £673.12 | 64.29% | `lar-bank-202606-0032`, `lar-bank-202607-0026`, `lar-bank-202607-0051`, `lar-bank-202608-0051`, `lar-bank-202609-0054`, `lar-bank-202610-0023`, `lar-bank-202610-0046` |
| combined_drift | altiplano coffee traders | £5,724.98 | 0.00% | `lar-bank-202609-0043`, `lar-bank-202609-0044`, `lar-bank-202610-0035`, `lar-bank-202610-0036`, `lar-bank-202608-0037`, `lar-bank-202608-0040`, `lar-bank-202611-0037`, `lar-bank-202611-0038` |

## Generalization check: Marram & Moth

`python -m src.edges --client marram-moth` used the same engine and configuration
on all 262 GBP lines for the exact client ID `marram-moth` from 1 June to
30 November 2026. No Larkhall feedback was applied. Calibration was estimated
from the Marram & Moth history with no threshold retuning.

The run found four pattern breaks and one price increase. The Inkwell timing
break and price increase are separate signals. The pattern-break hit rate was
2/3, and the price-increase hit rate was 3/8. No duplicate, client-drift,
combined-drift, or cash-chain alerts passed the screen.

| Edge | Counterparty | Stake | Probability | Source IDs |
| --- | --- | ---: | ---: | --- |
| pattern_break | lino baltic | £3,060.09 | 66.67% | `mam-bank-202609-0007`, `mam-bank-202609-0009`, `mam-bank-202609-0038`, `mam-bank-202609-0040` |
| price_increase | inkwell print studio | £2,753.14 | 37.50% | `mam-bank-202610-0009`, `mam-bank-202610-0039`, `mam-bank-202611-0017`, `mam-bank-202611-0043` |
| pattern_break | inkwell print studio | £1,512.00 | 66.67% | `mam-bank-202609-0023`, `mam-bank-202610-0009`, `mam-bank-202610-0039`, `mam-bank-202611-0017`, `mam-bank-202611-0043` |
| pattern_break | etsy | £1,092.06 | 66.67% | `mam-bank-202609-0021`, `mam-bank-202609-0030`, `mam-bank-202609-0042`, `mam-bank-202610-0006`, `mam-bank-202610-0019`, `mam-bank-202610-0029`, `mam-bank-202610-0037`, `mam-bank-202611-0002`, `mam-bank-202611-0014`, `mam-bank-202611-0025`, `mam-bank-202611-0036` |
| pattern_break | shopify | £204.30 | 66.67% | `mam-bank-202606-0003`, `mam-bank-202606-0005`, `mam-bank-202606-0009`, `mam-bank-202606-0010`, `mam-bank-202606-0012`, `mam-bank-202606-0013`, `mam-bank-202606-0014` |
