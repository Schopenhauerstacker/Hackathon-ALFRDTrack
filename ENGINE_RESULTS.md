# Task A engine results

The engine read 389 Larkhall bank lines from June–November 2026. No duplicates
or cash-chain risks were found; none of the 26 weekly £45 Brixton Market Pitch
payments was flagged. Edge source IDs resolve to the original statement rows.

## Coffee suppliers: bank and invoice reconciliation

Totals below are outflows, including one £9.50 bank fee per supplier per month.
Every supplier/month has two lines: the listed payment description plus
`INTL PAY FEE MERIDIAN GREEN C` or `INTL PAY FEE ALTIPLANO COFFEE`, respectively.
The payment descriptions are verbatim; the invoice references in them identify
the prior month's invoice. Inflows are all positive Larkhall bank postings, not
accrual revenue or kilograms sold.

| Bank month | Larkhall inflows | Meridian total (2 lines) | Meridian payment description | Altiplano total (2 lines) | Altiplano payment description |
| --- | ---: | ---: | --- | ---: | --- |
| June | £24,890.97 | £4,631.41 | MERIDIAN GREEN COFFE MGC-2026-0515 | £2,737.19 | ALTIPLANO COFFEE TRA ACT-2026-0518 |
| July | £38,230.54 | £4,705.40 | MERIDIAN GREEN COFFE MGC-2026-0615 | £2,811.89 | ALTIPLANO COFFEE TRA ACT-2026-0618 |
| August | £31,708.07 | £4,832.53 | MERIDIAN GREEN COFFE MGC-2026-0715 | £2,895.72 | ALTIPLANO COFFEE TRA ACT-2026-0718 |
| September | £36,751.10 | £7,349.77 | MERIDIAN GREEN COFFE MGC-2026-0815 | £5,102.75 | ALTIPLANO COFFEE TRA ACT-2026-0818 |
| October | £31,115.18 | £4,898.59 | MERIDIAN GREEN COFFE MGC-2026-0915 | £6,347.21 | ALTIPLANO COFFEE TRA ACT-2026-0918 |
| November | £36,708.51 | £11,377.44 | MERIDIAN GREEN COFFE MGC-2026-1014 | £7,785.17 | ALTIPLANO COFFEE TRA ACT-2026-1016 |

The June–August invoice PDFs are in
[`worked-examples/larkhall/bills`](keane-keith-pack/worked-examples/larkhall/bills);
the September–November PDFs are in
[`clients/larkhall/bills`](keane-keith-pack/clients/larkhall/bills).
The May invoices were not found. The June–August PDFs bill a single lot;
69 kg (Meridian) and 60 kg (Altiplano) describe sack sizes, not the total lot
weights. Dividing by those numbers would not give valid per-kg prices.

| Invoice month (payment month) | Meridian quantity, invoice total → unit price | Altiplano quantity, invoice total → unit price |
| --- | --- | --- |
| May (June) | Invoice not found | Invoice not found |
| June (July) | 1 lot, $6,200 → $6,200/lot; kg unknown | 1 lot, $3,700 → $3,700/lot; kg unknown |
| July (August) | 1 lot, $6,350 → $6,350/lot; kg unknown | 1 lot, $3,800 → $3,800/lot; kg unknown |
| August (September) | 1 lot, $9,800 → $9,800/lot; kg unknown | 1 lot, $6,800 → $6,800/lot; kg unknown |
| September (October) | 648 kg, $6,480 → **$10.00/kg** | 960 kg, $8,400 → **$8.75/kg** |
| October (November) | 1,500 kg, $15,000 → **$10.00/kg** | 1,140 kg, $10,260 → **$9.00/kg** |
| November (December, outside the bank feed) | 820 kg, $8,200 → $10.00/kg | 540 kg, $4,752 → $8.80/kg |

Three covering emails quote smaller lots than the matching PDFs, at the same
unit rates. Each is flagged on its supplier edge as **quantity billed exceeds
quantity quoted, check with supplier**.

| Invoice | Kg quoted in email | Kg billed in PDF | PDF total less email quote |
| --- | ---: | ---: | ---: |
| `MGC-2026-1014` | 785 | 1,500 | $15,000 − $7,850 = **$7,150** |
| `ACT-2026-0918` | 520 | 960 | $8,400 − $4,550 = **$3,850** |
| `ACT-2026-1016` | 600 | 1,140 | $10,260 − $5,400 = **$4,860** |

This audit uses the itemized PDFs for quantities: they reconcile to the bank debits at
roughly £0.754–£0.758/USD, whereas the smaller email totals would imply roughly
£1.39–£1.45/USD for those three payments. The supplied emails do not contain
attachments to resolve the discrepancy independently.

- **Meridian: volume.** From October to November settlement, the payment rose
  £6,478.85; about £6,456.99 was higher quantity (648 → 1,500 kg), with the
  remaining £21.86 attributable to the change in implied FX. The invoiced unit
  rate stayed $10/kg. The price alert is retained as **dismissed** for audit,
  outside the ranking. Annualized price-only stake is **£0**.
- **Altiplano: mostly volume, with a small invoiced rate increase.** Of the
  £1,437.96 payment increase, about £1,193.63 (83%) was volume and £28.34 FX.
  The remaining £215.99 was the change in the invoiced rate from $8.75 to
  $9.00/kg (+2.86%), potentially reflecting the change in product mix (the
  October invoice includes decaf). The bank-spend alert was replaced by an
  invoice-backed alert; combined amount/delay/frequency drift is supporting
  evidence, not a second stake. The invoice-verified unit-rate increase is
  ranked with probability **0.90** from document evidence. November's
  invoice shows a smaller order at $8.80/kg; the annualization is a run-rate
  estimate, not a forecast that the difference will persist.

**Annualization:** `(current USD/kg − prior USD/kg) × current kg/month × current
GBP/USD × 12`. The current settlement rate excludes bank fees:
`£7,775.67 ÷ $10,260` for Altiplano, giving
`($9.00 − $8.75) × 1,140 × (7,775.67 ÷ 10,260) × 12 = £2,591.89`.
The volume/FX breakdown values the extra kg at the prior USD/kg and current FX,
and values the FX movement on the prior USD invoice amount.

Larkhall inflows rose **18.0%** from October to November and **47.5%** from June
to November, but were **0.1% lower** in November than in September. They do not
track the supplier outflows closely enough to infer price or volume on their
own; invoice weights provide the direct evidence.

## Dashline and Stripe

All Dashline rows below are in `clients/larkhall/bank/2026-11.csv`. Match each
reference to the corresponding supplier PDF in
[`clients/larkhall/bills`](keane-keith-pack/clients/larkhall/bills).

| Bank ID | Date | Amount | Bank description | Source row |
| --- | --- | ---: | --- | ---: |
| `lar-bank-202611-0019` | 2026-11-09 | −£330.00 | DASHLINE COURIERS DL-UK-202610 | 19 |
| `lar-bank-202611-0020` | 2026-11-09 | −£195.00 | DASHLINE COURIERS DL-EXP-202610 | 20 |
| `lar-bank-202611-0063` | 2026-11-27 | −£408.00 | DASHLINE COURIERS DL-UK-202611 | 63 |
| `lar-bank-202611-0064` | 2026-11-27 | −£205.00 | DASHLINE COURIERS DL-EXP-202611 | 64 |

The later pair pays separate November invoices, not duplicate October
payments. The UK bills each cover one month of parcels, without a parcel
count. Each express invoice covers one Halfmoon shipment, at £195 in October
and £205 in November. Both batches happened to settle in November. The
Dashline stake is an annualized **batch-spend** change
(`(£613 − £504.50) × 365 ÷ 31 = £1,277.50`), not a per-parcel increase.

Stripe credited 26 weekly payouts; settlement amounts vary with sales.
Stripe inflow pattern breaks are excluded from detection and calibration.
Stripe outflows and other detector types are unaffected.

## Walk-forward calibration and verified list

The engine trains on a 56-day prefix, then advances by 14 days. It evaluates
each distinct alert after its first cutoff, using the greater of 14 days
or two estimated intervals, limited by the available history. A short final
fold counts if it reveals a later outcome. Confirmation means persistence in
the flagged direction or continued absence, not independent adjudication.
The holdout metric for cash-spend increases checks later cash totals. For
alerts that rely on walk-forward calibration, no evaluated outcomes means
**insufficient data**, with no probability or EV. A documented unit-price
increase instead gets **0.90** from the matched invoices, even without an
evaluable holdout. This is confidence in the documented rate change, not
a 90% chance it will persist. The invoice-rejected Meridian alert has
zero stake, probability and EV and is not ranked.
Combined drift is scored from the weighted absolute amount, delay and
frequency z-scores; merging the evidence does not add a second stake.

| Detector | Confirmed / evaluated |
| --- | ---: |
| Price increase (bank outflow proxy) | 4 / 5 |
| Verified unit-price increase | 0 / 0 (document evidence supplies 0.90 instead) |
| Client drift | 3 / 4 |
| Pattern break | 7 / 14 |
| Duplicate, combined drift, cash-chain risk | 0 / 0 each |

The 1 November training fold retains Altiplano's bank-spend signal: only
one matched invoice was available by that cutoff, so the fold could not
compare unit rates. This restores Dashline's bank-spend probability to 80%.

**Ranked stake: £11,254.59 across nine edges.** Altiplano's £2,591.89 moves
into the ranking; there are no insufficient-data alerts in this run.
**Stake counted once per counterparty: £8,246.19 across six counterparties**,
using the largest ranked stake per counterparty. The £3,008.40 difference is
the three separate, smaller pattern-break stakes. Neither total represents
confirmed losses, savings, or unique receivables balances.
Timing follow-up advances past missed slots without treating later on-schedule
payments as late. This removed the HMRC pattern alert: the two VAT outflows
are separate from the continuing monthly £673.12 PAYE/NIC payments.

### Why three payers have two ranked alerts

The audit checked the bank dates, amounts, and descriptions at the referenced
statement rows. Some of the same receipts appear in both edges, as follow-up
for the first change or as history for the second. That overlap does not
make the deviations duplicates. All three pairs were kept separate:

| Payer | Earlier pattern break | Later client drift | Why not merged |
| --- | --- | --- | --- |
| Pilgrim Coffee House | Receipt size: £1,625.90 on 20 Jul and £1,748.60 on 29 Jul (`lar-bank-202607-0043`, `lar-bank-202607-0062`), vs a £1,180 baseline. | Late timing: the signal began 18 Aug and triggered 18 Sep (`lar-bank-202609-0045`); subsequent gaps were 17 and 23 days vs a 9-day timing baseline. | The 18 Aug and 1 Sep receipts confirm larger amounts for the earlier edge and contribute to timing drift. The July trigger measures size, not lateness. |
| Tulse Hill Roost | Early timing: 3 and 24 Aug (`lar-bank-202608-0004`, `lar-bank-202608-0049`) were each 14 days ahead of the old 21-day schedule. | Late timing against the newer 10-day baseline: 23 Sep and 12 Oct (`lar-bank-202609-0056`, `lar-bank-202610-0021`) followed gaps of 20 and 19 days. | The 23 Sep receipt was still ahead of the old schedule but late against the newer cadence. The two edges capture opposite changes with different trigger dates and baselines. |
| Little Fern | Early timing: 3 and 19 Aug (`lar-bank-202608-0003`, `lar-bank-202608-0044`); 19 Aug was 8 days ahead of the old schedule. | Late timing against the newer 15-day baseline: 18 Sep started the signal and 9 Oct triggered it (`lar-bank-202609-0046`, `lar-bank-202610-0015`); the next two gaps were 24 days each. | The 18 Sep receipt is shared, but the August advance and October slowdown are opposite changes, not two alerts for the same delay. |

### `python -m src.edges` (ranked)

```text
price_increase | altiplano coffee traders | EV £2,332.70 | stake £2,591.89 | p=0.90
  ACT-2026-1016 bills $9.00/kg versus $8.75/kg on ACT-2026-0918.
  Annualized unit-price stake: $0.25/kg × 1,140 kg/month × £0.757863/USD × 12 = £2,591.89.
  The October invoice included decaf, so part of the change may reflect product mix.
  ACT-2026-0918: 520 kg quoted, 960 kg billed ($3,850.00 more); quantity billed exceeds quantity quoted, check with supplier.
  ACT-2026-1016: 600 kg quoted, 1,140 kg billed ($4,860.00 more); quantity billed exceeds quantity quoted, check with supplier.
  The recurring payment pattern also retired.
  On 2026-11-16, the combined amount, delay and frequency score was 5.90.
  Source IDs: lar-bank-202609-0043, lar-bank-202609-0044, lar-bank-202610-0035, lar-bank-202610-0036, lar-bank-202611-0037, lar-bank-202606-0025, lar-bank-202606-0026, lar-bank-202607-0045, lar-bank-202607-0047, lar-bank-202608-0037, lar-bank-202608-0040, lar-bank-202611-0038
client_drift | pilgrim coffee house | EV £1,222.01 | stake £1,629.35 | p=0.75
  The receipt on 2026-09-18 arrived 24 days after the baseline schedule.
  The late-payment CUSUM reached 7.10; the typical receipt is £1629.35.
  Source IDs: lar-bank-202606-0037, lar-bank-202607-0003, lar-bank-202607-0043, lar-bank-202607-0062, lar-bank-202608-0041, lar-bank-202609-0002, lar-bank-202609-0045, lar-bank-202610-0009, lar-bank-202610-0056
price_increase | dashline couriers | EV £1,022.00 | stake £1,277.50 | p=0.80
  Outflow on 2026-11-27 was £613.00, versus a median of £504.50.
  At the observed cadence, the 21.5% increase adds £1277.50 annually.
  billed spend increase, invoices have no parcel counts, so price vs volume cannot be separated
  The recurring payment pattern also retired.
  Source IDs: lar-bank-202610-0016, lar-bank-202610-0017, lar-bank-202611-0019, lar-bank-202611-0020, lar-bank-202611-0063, lar-bank-202611-0064, lar-bank-202607-0024, lar-bank-202607-0025, lar-bank-202608-0023, lar-bank-202608-0024, lar-bank-202609-0026, lar-bank-202609-0027
client_drift | tulse hill roost | EV £734.74 | stake £979.65 | p=0.75
  The receipt on 2026-10-12 arrived 19 days after the baseline schedule.
  The late-payment CUSUM reached 5.52; the typical receipt is £979.65.
  Source IDs: lar-bank-202607-0055, lar-bank-202608-0004, lar-bank-202608-0049, lar-bank-202609-0012, lar-bank-202609-0056, lar-bank-202610-0021, lar-bank-202611-0010, lar-bank-202611-0052
client_drift | little fern | EV £688.35 | stake £917.80 | p=0.75
  The receipt on 2026-10-09 arrived 7 days after the baseline schedule.
  The late-payment CUSUM reached 4.40; the typical receipt is £917.80.
  Source IDs: lar-bank-202608-0003, lar-bank-202608-0044, lar-bank-202609-0010, lar-bank-202609-0046, lar-bank-202610-0015, lar-bank-202611-0004, lar-bank-202611-0055
pattern_break | pilgrim coffee house | EV £590.00 | stake £1,180.00 | p=0.50
  The payment on 2026-07-29 deviated by 6.39 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 10.40.
  The baseline was £1180.00 every 14 days.
  Source IDs: lar-bank-202606-0003, lar-bank-202606-0037, lar-bank-202607-0003, lar-bank-202607-0043, lar-bank-202607-0062, lar-bank-202608-0041, lar-bank-202609-0002
pattern_break | tulse hill roost | EV £474.20 | stake £948.40 | p=0.50
  The payment on 2026-08-24 deviated by 14.00 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 27.00.
  The baseline was £948.40 every 21 days.
  Source IDs: lar-bank-202606-0018, lar-bank-202607-0014, lar-bank-202607-0055, lar-bank-202608-0004, lar-bank-202608-0049, lar-bank-202609-0012, lar-bank-202609-0056
pattern_break | little fern | EV £440.00 | stake £880.00 | p=0.50
  The payment on 2026-08-19 deviated by 5.40 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 7.77.
  The baseline was £880.00 every 19 days.
  Source IDs: lar-bank-202606-0014, lar-bank-202607-0008, lar-bank-202607-0044, lar-bank-202608-0003, lar-bank-202608-0044, lar-bank-202609-0010, lar-bank-202609-0046
pattern_break | camberwell corner cafe | EV £425.00 | stake £850.00 | p=0.50
  The payment on 2026-08-26 deviated by 6.74 effective standard deviations.
  The pattern retired after 2 recent watch deviations with CUSUM 13.16.
  The baseline was £850.00 every 20 days.
  Source IDs: lar-bank-202606-0024, lar-bank-202607-0015, lar-bank-202607-0056, lar-bank-202608-0013, lar-bank-202608-0055, lar-bank-202609-0018, lar-bank-202609-0061
```

### Dismissed after invoice verification

```text
price_increase | meridian green coffee | stake £0.00 | status=dismissed
  Rejected after invoice verification: volume changed from 648 to 1,500 kg at a constant $10.00/kg.
  MGC-2026-1014: 785 kg quoted, 1,500 kg billed ($7,150.00 more); quantity billed exceeds quantity quoted, check with supplier.
  Source IDs: lar-bank-202609-0035, lar-bank-202609-0037, lar-bank-202610-0027, lar-bank-202610-0028, lar-bank-202611-0027
```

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
