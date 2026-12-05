from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import pandas as pd
import yaml

from ._counterparty import normalize_counterparty
from ._supplier_payments import load_supplier_invoices, match_supplier_payments

try:
    from .data import load_transactions
except ModuleNotFoundError as exc:
    if exc.name != f"{__package__}.data":
        raise
    from ._tmp_data import load_transactions


ROOT = Path(__file__).resolve().parents[1]
_Flow = tuple[pd.Timestamp, str | None, float]


@dataclass(frozen=True)
class _Pattern:
    counterparty: str
    last_date: pd.Timestamp
    interval_days: int
    amount: float
    source_tx_ids: tuple[str, ...]
    monthly_payments: tuple[tuple[pd.Timestamp, float], ...] = ()


def _config() -> dict:
    with (ROOT / "config.yaml").open(encoding="utf-8") as config_file:
        return yaml.safe_load(config_file)


def _prepare(transactions: pd.DataFrame) -> pd.DataFrame:
    dates = pd.to_datetime(transactions["date"]).dt.normalize()
    return transactions.assign(date=dates).sort_values("date", kind="stable")


def _daily_balances(
    transactions: pd.DataFrame, start_balance: float | None
) -> pd.Series:
    if transactions.empty:
        raise ValueError("No transactions available to anchor the forecast")

    days = pd.date_range(transactions["date"].min(), transactions["date"].max())
    opening = 0.0 if start_balance is None else float(start_balance)
    running = transactions["amount"].cumsum()
    offset = opening
    if "balance" in transactions:
        offset = (transactions["balance"] - running).ffill().fillna(opening)
    closes = (running + offset).groupby(transactions["date"]).last()
    return closes.reindex(days).ffill().round(2)


def _stable_interval(daily: pd.Series, tolerance: float) -> float | None:
    gaps = daily.index.to_series().diff().dropna().dt.days
    if gaps.empty:
        return None
    interval = gaps.median()
    return interval if (gaps - interval).abs().max() <= tolerance else None


def _recurring_observations(daily: pd.Series, config: dict) -> tuple[pd.Series, float] | None:
    profile = config["profiling"]
    sharp_break_z = config["pattern_monitor"]["sharp_break_z"]
    tolerance = profile["sigma_floor_days"] * sharp_break_z
    if len(daily) < profile["min_occurrences"]:
        if len(daily) >= profile["monthly_min_occurrences"] and (daily.gt(0).all() or daily.lt(0).all()):
            interval = _stable_interval(daily, tolerance)
            min_days = profile["monthly_min_interval_days"]
            max_days = profile["monthly_max_interval_days"]
            if interval is not None and min_days <= interval <= max_days:
                return daily, interval
        return None
    interval = _stable_interval(daily, tolerance)
    if interval is not None:
        return daily, interval
    if len(daily) == profile["min_occurrences"]:
        return None

    candidates = []
    amount_outliers = []
    for date, amount in daily.items():
        retained = daily.drop(date)
        interval = _stable_interval(retained, tolerance)
        if interval is None:
            continue
        candidate = (retained, interval)
        candidates.append(candidate)
        median = retained.median()
        sigma = max(
            profile["mad_scale"] * (retained - median).abs().median(),
            profile["sigma_floor_amount_pct"] * abs(median),
        )
        if abs(amount - median) > sharp_break_z * sigma:
            amount_outliers.append(candidate)
    if len(candidates) == 1:
        return candidates[0]
    if len(amount_outliers) == 1:
        return amount_outliers[0]
    return None


def _fit_patterns(transactions: pd.DataFrame, config: dict) -> list[_Pattern]:
    patterns = []
    for counterparty, group in transactions.groupby("counterparty"):
        daily = group.groupby("date")["amount"].sum()
        daily = daily[daily != 0]
        recurring = _recurring_observations(daily, config)
        if recurring is None:
            continue
        retained, interval = recurring
        amount = float(retained.median())
        if not amount:
            continue
        source_ids = tuple(group.loc[group["date"].isin(retained.index), "tx_id"]) if "tx_id" in group else ()
        monthly_payments = ()
        if len(daily) == 2 and len(daily) < config["profiling"]["min_occurrences"]:
            monthly_payments = tuple(retained.items())
        patterns.append(
            _Pattern(counterparty, retained.index[-1], int(interval + 0.5), amount, source_ids, monthly_payments)
        )
    return patterns


def monthly_confirmation_questions(transactions: pd.DataFrame | None = None) -> list[str]:
    if transactions is None:
        transactions = load_transactions()
    patterns = _fit_patterns(_prepare(transactions), _config())
    questions = []
    for pattern in patterns:
        if not pattern.monthly_payments:
            continue
        (first_date, first_amount), (second_date, second_amount) = pattern.monthly_payments
        direction = "to" if first_amount < 0 else "from"
        party = pattern.counterparty.title()
        first = f"{first_date.day} {first_date:%b %Y}"
        second = f"{second_date.day} {second_date:%b %Y}"
        payment = f"£{abs(first_amount):,.2f} {direction} {party} on {first}"
        if first_amount == second_amount:
            payment += f" and {second}"
        else:
            payment += f" and £{abs(second_amount):,.2f} on {second}"
        questions.append(f"{payment}. Is this a monthly payment?")
    return questions


def supplier_payment_timing() -> dict:
    invoices = load_supplier_invoices(ROOT / "keane-keith-pack")
    return match_supplier_payments(invoices, _prepare(load_transactions()))


def _scheduled_flows(
    patterns: list[_Pattern], as_of: pd.Timestamp, end: pd.Timestamp, scenario: list[dict] | None = None
) -> list[_Flow]:
    delays = {}
    removed = set()
    flows = []
    for item in scenario or []:
        if set(item) == {"delay"}:
            delay = item["delay"]
            counterparty = normalize_counterparty(delay["counterparty"])
            days = delay["days"]
            if not isinstance(days, int) or isinstance(days, bool) or days < 0:
                raise ValueError("Delay days must be a nonnegative integer")
            delays[counterparty] = delays.get(counterparty, 0) + days
        elif set(item) == {"remove"}:
            removed.add(normalize_counterparty(item["remove"]["counterparty"]))
        elif set(item) == {"one_off"}:
            one_off = item["one_off"]
            date = pd.Timestamp(one_off["date"]).normalize()
            if as_of < date <= end:
                flows.append((date, None, float(one_off["amount"])))
        else:
            raise ValueError("Scenario items must contain one delay, remove or one_off")

    for pattern in patterns:
        party = normalize_counterparty(pattern.counterparty)
        if party in removed:
            continue
        interval = pd.Timedelta(days=pattern.interval_days)
        periods = (as_of - pattern.last_date) // interval + 1
        delay = pd.Timedelta(days=delays.get(party, 0))
        date = pattern.last_date + periods * interval + delay
        while date <= end:
            flows.append((date, pattern.counterparty, pattern.amount))
            date += interval
    return flows


def _project(
    start_balance: float,
    dates: pd.DatetimeIndex,
    flows: list[_Flow],
) -> pd.DataFrame:
    daily_amount = pd.Series(0.0, index=dates)
    for date, _, amount in flows:
        daily_amount.at[date] += amount
    return pd.DataFrame({"date": dates, "balance": (start_balance + daily_amount.cumsum()).round(2).to_numpy()})


def _forecast_projection(
    transactions: pd.DataFrame, config: dict, start_balance: float | None, days: int, scenario: list[dict] | None
) -> tuple[pd.DataFrame, list[_Pattern], list[_Flow]]:
    if days < 0:
        raise ValueError("Forecast days cannot be negative")
    if transactions.empty:
        raise ValueError("No transactions available to anchor the forecast")
    as_of = transactions["date"].iloc[-1]
    if start_balance is None:
        start_balance = _daily_balances(transactions, config["forecast"]["start_balance"]).iloc[-1]
    dates = pd.date_range(as_of + pd.Timedelta(days=1), periods=days)
    end = as_of + pd.Timedelta(days=days)
    patterns = _fit_patterns(transactions, config)
    flows = _scheduled_flows(patterns, as_of, end, scenario)
    return _project(float(start_balance), dates, flows), patterns, flows


def forecast_balance(start_balance: float | None, days: int, scenario: list[dict] | None) -> pd.DataFrame:
    forecast, _, _ = _forecast_projection(_prepare(load_transactions()), _config(), start_balance, days, scenario)
    return forecast


def _existing_buffer(transactions: pd.DataFrame, config: dict) -> tuple[float, str]:
    buffer = config["forecast"]["buffer"]
    if buffer is not None:
        return round(float(buffer), 2), "config_buffer"
    months = transactions["date"].dt.to_period("M")
    monthly_outflow = (-transactions["amount"].clip(upper=0)).groupby(months).sum()
    observed_months = pd.period_range(months.min(), months.max(), freq="M")
    buffer = monthly_outflow.reindex(observed_months, fill_value=0).mean() / 2
    return round(float(buffer), 2), "half_avg_monthly_outflow"


def simulate(scenario: list[dict]) -> dict:
    transactions = _prepare(load_transactions())
    config = _config()
    settings = config["forecast"]
    forecast, _, _ = _forecast_projection(transactions, config, None, settings["horizon_days"], scenario)
    buffer, _ = _existing_buffer(transactions, config)
    minimum = forecast.loc[forecast["balance"].idxmin()]
    return {
        "min_balance": float(minimum["balance"]),
        "min_date": minimum["date"].date().isoformat(),
        "days_below_buffer": int((forecast["balance"] < buffer).sum()),
        "buffer": buffer,
    }


def _cash_backtest(transactions: pd.DataFrame, config: dict) -> tuple[float | None, list[float]]:
    # The backtest imports the shared recurring forecasting helpers from this module.
    try:
        from .backtest import _recurring_backtest

        results, folds = _recurring_backtest(transactions, config)
    except Exception:
        return None, []
    mae_7d = results["mean"]["mae_7d"]
    if not folds or mae_7d is None or not isfinite(mae_7d):
        return None, []
    return mae_7d, [float(fold.balances["balance"].min()) for fold in folds]


def _rolling_outflow_buffer(
    transactions: pd.DataFrame, window_days: int,
) -> tuple[float, str, str] | None:
    if window_days < 1:
        raise ValueError("Cash buffer window must be positive")
    net = transactions.groupby("date")["amount"].sum()
    dates = pd.date_range(net.index.min(), net.index.max())
    if len(dates) < window_days:
        return None
    rolling_net = net.reindex(dates, fill_value=0).rolling(window_days).sum().round(2)
    end = rolling_net.idxmin()
    start = end - pd.Timedelta(days=window_days - 1)
    return max(0.0, -float(rolling_net.at[end])), start.date().isoformat(), end.date().isoformat()


def cash_optimization() -> dict:
    config = _config()
    settings = config["cash_optimization"]
    rate = float(settings["rate"])
    if not settings.get("enabled", False):
        return {
            "enabled": False,
            "ladder": [],
            "total_investable": 0.0,
            "total_estimated_annual_gain": 0.0,
            "total_horizon_gain": 0.0,
            "buffer": None,
            "buffer_rule": "disabled",
            "rate": rate,
            "edge": None,
        }
    transactions = _prepare(load_transactions())
    k = float(settings["k"])
    horizons = sorted(settings.get("horizons", (7, 30, 90)), reverse=True)
    current_balance = float(_daily_balances(transactions, config["forecast"]["start_balance"]).iloc[-1])
    forecast, patterns, flows = _forecast_projection(transactions, config, current_balance, horizons[0], None)
    mae_7d, fold_minima = _cash_backtest(transactions, config)
    buffer_rule = settings.get("buffer_rule", "rolling_30d_max_outflow")
    buffer_window_start = buffer_window_end = None
    if buffer_rule == "rolling_30d_max_outflow":
        history_buffer = _rolling_outflow_buffer(transactions, settings["buffer_window_days"])
        if history_buffer is None:
            buffer, buffer_rule = _existing_buffer(transactions, config)
        else:
            buffer, buffer_window_start, buffer_window_end = history_buffer
    elif buffer_rule == "backtest_mae_7d":
        if mae_7d is None:
            buffer, buffer_rule = _existing_buffer(transactions, config)
        else:
            buffer = k * mae_7d
    else:
        raise ValueError(f"Unknown cash buffer rule: {buffer_rule!r}")

    ladder = []
    low_dates = []
    total_investable = 0.0
    for horizon in horizons:
        minimum = forecast.loc[forecast["balance"].iloc[:horizon].idxmin()]
        min_balance, min_date = float(minimum["balance"]), minimum["date"]
        low_dates.append(min_date)
        investable = max(0.0, min(current_balance, min_balance) - buffer)
        amount = investable - total_investable
        total_investable = investable
        annualized_gain = amount * rate
        ladder.append({
            "horizon_days": horizon,
            "amount": amount,
            "min_balance": min_balance,
            "min_date": min_date.date().isoformat(),
            "estimated_gain": annualized_gain * horizon / 365,
            "annualized_gain": annualized_gain,
        })

    total_estimated_annual_gain = total_investable * rate
    total_horizon_gain = sum(rung["estimated_gain"] for rung in ladder)
    folds_above_buffer = sum(minimum > buffer for minimum in fold_minima)
    n_folds = len(fold_minima)
    probability = folds_above_buffer / n_folds if n_folds else 0.0
    last_low = max(low_dates)
    outflow_parties = {party for date, party, amount in flows if date <= last_low and amount < 0}
    source_tx_ids = list(dict.fromkeys(
        tx_id for pattern in patterns if pattern.counterparty in outflow_parties for tx_id in pattern.source_tx_ids
    ))
    evidence = (
        f"Forecast minimums stayed above the buffer in {folds_above_buffer} of {n_folds} development folds."
        if n_folds else "No usable backtest was available to estimate the share of folds above the buffer."
    )
    if total_investable > 0:
        capacity_fact = (
            f"With a £{buffer:,.2f} buffer, the forecast supports investing £{total_investable:,.2f} "
            "over the selected terms."
        )
    else:
        if current_balance <= buffer:
            limiting_balance = f"the current balance of £{current_balance:,.2f}"
        else:
            shortest = ladder[-1]
            limiting_balance = f"the {shortest['horizon_days']}-day forecast minimum of £{shortest['min_balance']:,.2f}"
        capacity_fact = f"£0.00 is investable because {limiting_balance} does not exceed the £{buffer:,.2f} buffer."

    return {
        "enabled": True,
        "ladder": ladder,
        "total_investable": total_investable,
        "total_estimated_annual_gain": total_estimated_annual_gain,
        "total_horizon_gain": total_horizon_gain,
        "buffer": buffer,
        "buffer_rule": buffer_rule,
        "rate": rate,
        "edge": {
            "edge_id": "edge-idle-cash",
            "type": "idle_cash",
            "counterparty": "treasury",
            "amount_at_stake": total_estimated_annual_gain,
            "probability": probability,
            "expected_value": probability * total_estimated_annual_gain,
            "source_tx_ids": source_tx_ids,
            "stats": {
                "buffer": buffer, "buffer_rule": buffer_rule, "rate": rate,
                "buffer_window_start": buffer_window_start, "buffer_window_end": buffer_window_end,
                "k": k, "mae_7d": mae_7d, "total_investable": total_investable,
                "total_horizon_gain": total_horizon_gain, "horizons": horizons,
                "folds_above_buffer": folds_above_buffer, "n_folds": n_folds,
            },
            "explanation_facts": [
                capacity_fact,
                f"At an indicative {rate:.2%} rate, the annualized gain is £{total_estimated_annual_gain:,.2f}.",
                evidence,
            ],
            "status": "open",
        },
    }
