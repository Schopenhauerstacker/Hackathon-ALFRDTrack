from collections import defaultdict, deque
from dataclasses import dataclass
from importlib import import_module
from statistics import fmean, pstdev

import pandas as pd

from .forecast import (
    _config, _daily_balances, _fit_patterns, _prepare, _project, _rolling_outflow_buffer,
    _scheduled_flows, load_transactions,
)

try:
    edges = import_module(".edges", package=__package__)
except ModuleNotFoundError as exc:
    if exc.name != f"{__package__}.edges":
        raise
    edges = None


HORIZONS = (1, 7, 14)
METRICS = (
    *(f"mae_{h}d" for h in HORIZONS),
    *(f"skill_{h}d" for h in HORIZONS),
    "flow_hit_rate_2d", "n_patterns", "n_retired",
)
COMPARISON_METRICS = (
    "non_recurring_daily_average",
    *(f"{metric}_{h}d" for h in HORIZONS for metric in ("mae", "skill", "naive_mae")),
)
DAY = pd.Timedelta(days=1)


@dataclass
class _ScoredWindow:
    metrics: dict
    balances: pd.DataFrame
    comparison: dict


def _pattern_breaks(transactions: pd.DataFrame) -> list[dict] | None:
    monitor = getattr(edges, "monitor_patterns", None)
    if monitor is None:
        return None
    return [edge for edge in monitor(transactions) if edge["type"] == "pattern_break"]


def _flow_hit_rate(flows: list[tuple], actual: pd.DataFrame, tolerance_days: int) -> float | None:
    if not flows:
        return None
    candidates = defaultdict(deque)
    by_day = actual.groupby(["date", "counterparty"])["amount"].sum()
    for (date, party), amount in by_day.items():
        if amount:
            candidates[party, amount > 0].append(date)

    tolerance = tolerance_days * DAY
    hits = 0
    for date, party, amount in sorted(flows):
        dates = candidates[party, amount > 0]
        while dates and dates[0] < date - tolerance:
            dates.popleft()
        if dates and dates[0] <= date + tolerance:
            dates.popleft()
            hits += 1
    return hits / len(flows)


def _score_window(
    transactions: pd.DataFrame, balances: pd.Series, train_start: pd.Timestamp,
    test_start: pd.Timestamp, test_end: pd.Timestamp, config: dict, *, include_comparison: bool,
) -> _ScoredWindow:
    train_end = test_start - DAY
    train = transactions[transactions["date"].between(train_start, train_end)]
    actual = transactions[transactions["date"].between(test_start, test_end)]
    patterns = _fit_patterns(train, config)
    flows = _scheduled_flows(patterns, train_end, test_end)
    dates = pd.date_range(test_start, test_end)
    forecast = _project(float(balances.at[train_end]), dates, flows)
    forecast["actual"] = balances.loc[dates].to_numpy()

    dates_used = {
        "train_start": train_start.date().isoformat(),
        "train_end": train_end.date().isoformat(),
        "test_start": test_start.date().isoformat(),
        "test_end": test_end.date().isoformat(),
    }
    retired = _pattern_breaks(train)
    fold = {
        **dates_used,
        "flow_hit_rate_2d": _flow_hit_rate(flows, actual, config["backtest"]["flow_hit_tolerance_days"]),
        "n_patterns": len(patterns),
        "n_retired": None if retired is None else len({edge["counterparty"] for edge in retired}),
    }
    comparison = {}
    if include_comparison:
        recurring_parties = {pattern.counterparty for pattern in patterns}
        non_recurring = train.loc[~train["counterparty"].isin(recurring_parties), "amount"]
        daily_average = float(non_recurring.sum()) / (test_start - train_start).days
        comparison = {**dates_used, "non_recurring_daily_average": daily_average}

    # Keep the trained schedule fixed; rebase each horizon on the last available close.
    window = pd.date_range(train_end, test_end)
    actual_close = balances.loc[window].to_numpy()
    planned_close = _project(0.0, window, flows)["balance"].to_numpy()
    if include_comparison:
        comparison_close = planned_close + (window - train_end).days.to_numpy() * daily_average
        forecast["comparison"] = (float(balances.at[train_end]) + comparison_close[1:]).round(2)
    for h in HORIZONS:
        mae = skill = naive_mae = comparison_mae = comparison_skill = None
        if len(window) > h:
            actual_change = (actual_close[h:] - actual_close[:-h]).round(2)
            planned_change = (planned_close[h:] - planned_close[:-h]).round(2)
            mae = float(abs(actual_change - planned_change).mean())
            naive_mae = float(abs(actual_change).mean())
            if naive_mae:
                skill = 1 - mae / naive_mae
            if include_comparison:
                comparison_change = (planned_change + h * daily_average).round(2)
                comparison_mae = float(abs(actual_change - comparison_change).mean())
                if naive_mae:
                    comparison_skill = 1 - comparison_mae / naive_mae
        fold[f"mae_{h}d"] = mae
        fold[f"skill_{h}d"] = skill
        if include_comparison:
            comparison[f"mae_{h}d"] = comparison_mae
            comparison[f"skill_{h}d"] = comparison_skill
            comparison[f"naive_mae_{h}d"] = naive_mae
    return _ScoredWindow(fold, forecast, comparison)


def _evaluate(
    transactions: pd.DataFrame, config: dict, *, include_comparison: bool = False,
    include_holdout_comparison: bool = True,
) -> tuple[list[_ScoredWindow], _ScoredWindow]:
    balances = _daily_balances(transactions, config["forecast"]["start_balance"])
    settings = config["backtest"]
    train_days, test_days, step_days, holdout_days = (
        settings[key] for key in ("train_days", "test_days", "step_days", "holdout_days")
    )
    if min(train_days, test_days, step_days, holdout_days) < 1:
        raise ValueError("Backtest window lengths and step must be positive")
    if len(balances) < train_days + test_days + holdout_days:
        raise ValueError("Not enough history for a complete backtest fold and holdout")

    first_date, last_date = balances.index[[0, -1]]
    holdout_start = last_date - (holdout_days - 1) * DAY
    folds = []
    train_start = first_date
    while True:
        test_start = train_start + train_days * DAY
        test_end = test_start + (test_days - 1) * DAY
        if test_end >= holdout_start:
            break
        folds.append(_score_window(
            transactions, balances, train_start, test_start, test_end, config,
            include_comparison=include_comparison,
        ))
        train_start += step_days * DAY
    holdout = _score_window(
        transactions, balances, holdout_start - train_days * DAY, holdout_start, last_date, config,
        include_comparison=include_comparison and include_holdout_comparison,
    )
    return folds, holdout


def _summarize(folds: list[dict], holdout: dict, metrics: tuple[str, ...]) -> dict:
    mean, std = {}, {}
    for key in metrics:
        values = [fold[key] for fold in folds if fold[key] is not None]
        mean[key] = fmean(values) if values else None
        std[key] = pstdev(values) if values else None
    return {"folds": folds, "mean": mean, "std": std, "holdout": holdout}


def _recurring_backtest(
    transactions: pd.DataFrame, config: dict,
) -> tuple[dict, list[_ScoredWindow]]:
    folds, holdout = _evaluate(transactions, config)
    return _summarize([fold.metrics for fold in folds], holdout.metrics, METRICS), folds


def run_backtest() -> dict:
    results, _ = _recurring_backtest(_prepare(load_transactions()), _config())
    return results


def run_backtest_comparison() -> dict:
    folds, holdout = _evaluate(_prepare(load_transactions()), _config(), include_comparison=True)
    return _summarize([fold.comparison for fold in folds], holdout.comparison, COMPARISON_METRICS)


def backtest_summary() -> dict:
    results = run_backtest()
    return {
        "mean_skill_7d": results["mean"]["skill_7d"],
        "mean_flow_hit_rate_2d": results["mean"]["flow_hit_rate_2d"],
        "n_folds": len(results["folds"]),
        "holdout_skill_7d": results["holdout"]["skill_7d"],
    }


def _idle_cash_decision(history: pd.DataFrame, as_of: pd.Timestamp, config: dict) -> dict:
    days = 7
    settings = config["cash_optimization"]
    today = float(_daily_balances(history, config["forecast"]["start_balance"]).iloc[-1])
    window_history = pd.concat([
        history[["date", "amount"]], pd.DataFrame({"date": [as_of], "amount": [0.0]}),
    ], ignore_index=True)
    buffer, _, _ = _rolling_outflow_buffer(window_history, settings["buffer_window_days"])
    end = as_of + days * DAY
    dates = pd.date_range(as_of + DAY, end)
    flows = _scheduled_flows(_fit_patterns(history, config), as_of, end)
    forecast = _project(today, dates, flows)["balance"]
    amount = max(0.0, round(min(today, float(forecast.min())) - buffer, 2))
    return {
        "date": as_of.date().isoformat(), "buffer": buffer, "balance_at_decision": today,
        "forecast_balances": forecast.tolist(), "amount_invested": amount,
        "interest": amount * float(settings["rate"]) * days / 365,
    }


def backtest_idle_cash(start_offset: int = 0) -> dict:
    if not 0 <= start_offset < 7:
        raise ValueError("Start offset must be between zero and six days")
    history = _prepare(load_transactions())
    config = _config()
    actual = _daily_balances(history, config["forecast"]["start_balance"])
    first = actual.index[0] + (config["cash_optimization"]["buffer_window_days"] - 1 + start_offset) * DAY
    decisions = []
    for as_of in pd.date_range(first, actual.index[-1] - 7 * DAY, freq=7 * DAY):
        decision = _idle_cash_decision(history[history["date"] <= as_of], as_of, config)
        lockup = actual.loc[as_of + DAY:as_of + 7 * DAY]
        available = (lockup - decision["amount_invested"]).round(2)
        low = available.idxmin()
        zero_days = available.index[available < 0]
        buffer_days = available.index[available < decision["buffer"]]
        debits = history.loc[
            (history["date"] > as_of) & (history["date"] <= low) & (history["amount"] < 0)
        ]
        decisions.append({
            **decision,
            "min_date": low.date().isoformat(), "min_actual_balance": float(lockup.at[low]),
            "min_available_balance": float(available.at[low]),
            "below_zero_dates": [day.date().isoformat() for day in zero_days],
            "below_buffer_dates": [day.date().isoformat() for day in buffer_days],
            "shortfall_debits": [
                {"date": row.date.date().isoformat(), "counterparty": row.counterparty,
                 "amount": float(row.amount), "tx_id": row.tx_id}
                for row in debits.itertuples(index=False)
            ] if len(zero_days) or len(buffer_days) else [],
        })
    invested = [d for d in decisions if d["amount_invested"] > 0]
    return {
        "first_decision_date": first.date().isoformat() if decisions else None,
        "decisions": decisions,
        "decision_count": len(decisions), "investment_count": len(invested),
        "total_interest": sum(d["interest"] for d in decisions),
        "average_amount_invested": fmean(d["amount_invested"] for d in invested) if invested else None,
        "below_zero_count": sum(bool(d["below_zero_dates"]) for d in invested),
        "below_buffer_count": sum(bool(d["below_buffer_dates"]) for d in invested),
        "below_zero_without_investment": sum(bool(d["below_zero_dates"]) for d in decisions if not d["amount_invested"]),
        "below_buffer_without_investment": sum(bool(d["below_buffer_dates"]) for d in decisions if not d["amount_invested"]),
    }
