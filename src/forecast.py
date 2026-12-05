from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml

from ._counterparty import normalize_counterparty

try:
    from .data import load_transactions
except ModuleNotFoundError as exc:
    if exc.name != f"{__package__}.data":
        raise
    from ._tmp_data import load_transactions


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class _Pattern:
    counterparty: str
    last_date: pd.Timestamp
    interval_days: int
    amount: float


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
        recurring = _recurring_observations(daily[daily != 0], config)
        if recurring is None:
            continue
        retained, interval = recurring
        amount = float(retained.median())
        if not amount:
            continue
        patterns.append(_Pattern(counterparty, retained.index[-1], int(interval + 0.5), amount))
    return patterns


def _scheduled_flows(
    patterns: list[_Pattern], as_of: pd.Timestamp, end: pd.Timestamp, scenario: list[dict] | None = None
) -> list[tuple[pd.Timestamp, str | None, float]]:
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
    flows: list[tuple[pd.Timestamp, str | None, float]],
) -> pd.DataFrame:
    daily_amount = pd.Series(0.0, index=dates)
    for date, _, amount in flows:
        daily_amount.at[date] += amount
    return pd.DataFrame({"date": dates, "balance": (start_balance + daily_amount.cumsum()).round(2).to_numpy()})


def _forecast(
    transactions: pd.DataFrame, config: dict, start_balance: float | None, days: int, scenario: list[dict] | None
) -> pd.DataFrame:
    if days < 0:
        raise ValueError("Forecast days cannot be negative")
    if transactions.empty:
        raise ValueError("No transactions available to anchor the forecast")
    as_of = transactions["date"].iloc[-1]
    if start_balance is None:
        start_balance = _daily_balances(transactions, config["forecast"]["start_balance"]).iloc[-1]
    dates = pd.date_range(as_of + pd.Timedelta(days=1), periods=days)
    end = as_of + pd.Timedelta(days=days)
    flows = _scheduled_flows(_fit_patterns(transactions, config), as_of, end, scenario)
    return _project(float(start_balance), dates, flows)


def forecast_balance(start_balance: float | None, days: int, scenario: list[dict] | None) -> pd.DataFrame:
    return _forecast(_prepare(load_transactions()), _config(), start_balance, days, scenario)


def simulate(scenario: list[dict]) -> dict:
    transactions = _prepare(load_transactions())
    config = _config()
    settings = config["forecast"]
    forecast = _forecast(transactions, config, None, settings["horizon_days"], scenario)
    buffer = settings["buffer"]
    if buffer is None:
        months = transactions["date"].dt.to_period("M")
        monthly_outflow = (-transactions["amount"].clip(upper=0)).groupby(months).sum()
        observed_months = pd.period_range(months.min(), months.max(), freq="M")
        buffer = monthly_outflow.reindex(observed_months, fill_value=0).mean() / 2
    buffer = round(float(buffer), 2)
    minimum = forecast.loc[forecast["balance"].idxmin()]
    return {
        "min_balance": float(minimum["balance"]),
        "min_date": minimum["date"].date().isoformat(),
        "days_below_buffer": int((forecast["balance"] < buffer).sum()),
        "buffer": buffer,
    }
