# TASK A: Detection engine

Branch: feat/engine
Files you own: src/data.py, src/edges.py, tests/test_edges.py, data/DATA_DICTIONARY.md, ENGINE_RESULTS.md
Read CONTRACT.md first. Follow its interfaces exactly. Read thresholds from config.yaml.

## Steps

1. Inspect the dataset first. Write data/DATA_DICTIONARY.md: columns, types, date range,
   currencies, number of rows, number of unique counterparties, whether balances exist.
   Commit and push this file immediately so the team can read it.

2. Implement load_transactions() for this dataset, matching the contract columns.
   Normalize counterparties: lowercase, strip reference numbers, dates, card suffixes,
   so the same supplier groups together. Print the top 20 counterparties by count to check.

3. Profiling. For each counterparty with >= min_occurrences transactions over the rolling window:
   median and MAD of amount, median and MAD of interval between payments, usual day of month.
   sigma_eff = max(mad_scale * MAD, sigma_floor_amount_pct * |median|) for amounts,
   and max(mad_scale * MAD, sigma_floor_days) for intervals.

4. Detectors, each producing Edges per the contract:
   - duplicate: same counterparty, amount within amount_tolerance_pct, gap < max_gap_days,
     where historical median interval > min_median_interval_days.
     amount_at_stake = duplicated amount.
   - price_increase: recurring outflow whose latest amount exceeds the median by > min_increase_pct.
     amount_at_stake = annualized difference.
   - client_drift: recurring inflow whose payment day drifts later.
     CUSUM on delay z-scores: C_t = max(0, C_{t-1} + |z_t| - cusum_delta), flag if C_t > cusum_threshold.
     amount_at_stake = typical payment amount.

5. Pattern monitor with states active / watch / retired:
   - |z| > sharp_break_z: retired.
   - |z| > watch_z: watch. watch_deviations deviations within the last watch_lookback observations: retired.
   - CUSUM above threshold: retired.
   - Expected payment absent after expected date + missing_payment_sigma * sigma: counts as a deviation.
   - Each retirement creates a pattern_break Edge.
   - A single isolated outlier must NOT retire a pattern.

6. probability: simple documented rules per detector (for example, more past occurrences and
   larger z give higher probability). expected_value = probability * amount_at_stake.
   explanation_facts: 2 to 4 short factual sentences built in Python from the stats.

7. apply_feedback(edge_id, feedback) per the contract. Persist to data/feedback.json and apply
   it on every get_edges() call (dismissed edges disappear, exceptions suppress matching edges,
   interval adjustments change the pattern).

8. Tests in tests/test_edges.py with synthetic data: duplicate, price increase, slow drift,
   missing payment, fixed-amount subscription (sigma floor works), isolated outlier (no retirement),
   feedback that removes an edge.

9. Add a main: `python -m src.edges` prints the top 10 edges. Run it on the real data and paste
   the output into ENGINE_RESULTS.md. Commit and push.

## Done when
Tests pass, ENGINE_RESULTS.md shows real edges, branch pushed.
