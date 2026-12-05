# TASK B: Forecast, what-if and walk-forward backtest

Branch: feat/forecast
Files you own: src/forecast.py, src/backtest.py, src/plots.py, tests/test_forecast.py, BACKTEST_RESULTS.md
Read CONTRACT.md first. Follow its interfaces exactly. Read thresholds from config.yaml.

Until Task A is merged, write a minimal temporary loader in src/_tmp_data.py that returns the
contract columns from the dataset. Switch to src/data.py when available.

## Steps

1. Recurring flow detection: counterparties with >= 3 transactions and a stable interval.
   Project each recurring flow forward using median amount and median interval.

2. forecast_balance(start_balance, days, scenario): daily balance projection.
   If start_balance is None, use the last known balance in the data, else config.yaml.
   If the data has no balance column, reconstruct it from cumulative amounts and config start_balance.
   Support scenario items from the contract (delay, remove, one_off), as a list.

3. simulate(scenario): min_balance, min_date, days_below_buffer, buffer.
   buffer from config.yaml, or 0.5 * average monthly outflow if null.

4. Walk-forward backtest, run_backtest():
   - train_days training window, test_days test window, step_days step, over the full range.
   - Keep the final holdout_days as an untouched holdout, reported separately.
   - Per fold: forecast daily balance, MAE at horizons 1, 7 and 14 days,
     flow hit rate within flow_hit_tolerance_days, number of patterns,
     number retired (import monitor from src.edges if available, else null).
   - Naive baseline: balance(t+h) = balance(t). skill_h = 1 - MAE_model / MAE_naive.
   - Output per the contract: folds, mean, std, holdout.
   - backtest_summary(): mean skill at 7 days, mean flow hit rate, n folds, holdout skill at 7 days.

5. src/plots.py: plot_pattern(counterparty) and plot_backtest() per the contract. Save PNGs in outputs/.

6. Tests in tests/test_forecast.py: a delay scenario moves the minimum date;
   backtest runs end to end on synthetic data; naive baseline is computed correctly.

7. Run run_backtest() on the real data, write the per-fold table, mean, std and holdout into
   BACKTEST_RESULTS.md. Commit and push.

## Done when
Tests pass, BACKTEST_RESULTS.md has real numbers, both PNGs generated, branch pushed.
