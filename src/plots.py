import re
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from ._counterparty import normalize_counterparty
from .backtest import _evaluate, _pattern_breaks
from .forecast import ROOT, _config, _prepare, load_transactions


OUTPUTS = ROOT / "outputs"


def _save(fig, filename: str) -> str:
    path: Path = OUTPUTS / filename
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=160, bbox_inches="tight")
    finally:
        plt.close(fig)
    return str(path)


def plot_pattern(counterparty: str) -> str:
    transactions = _prepare(load_transactions())
    party = normalize_counterparty(counterparty)
    config = _config()
    selected = transactions[transactions["counterparty"].map(normalize_counterparty) == party]
    if selected.empty:
        raise ValueError(f"No transactions for {counterparty!r}")
    profile = config["profiling"]
    amounts = selected.set_index("date")["amount"]
    rolling = amounts.rolling(
        f"{profile['rolling_window_days']}D", min_periods=profile["min_occurrences"]
    )
    median = rolling.median()
    mad = rolling.apply(lambda values: np.median(abs(values - np.median(values))), raw=True)
    sigma = np.maximum(profile["mad_scale"] * mad, profile["sigma_floor_amount_pct"] * abs(median))
    retired_ids = {
        tx_id
        for edge in _pattern_breaks(transactions) or []
        if normalize_counterparty(edge["counterparty"]) == party
        for tx_id in edge["source_tx_ids"]
    }
    retired = selected["tx_id"].isin(retired_ids)

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.scatter(selected.loc[~retired, "date"], selected.loc[~retired, "amount"], label="Transactions", zorder=3)
    if retired.any():
        ax.scatter(selected.loc[retired, "date"], selected.loc[retired, "amount"],
                   color="red", label="Retired", zorder=4)
    ax.plot(median.index, median, color="tab:blue", label="Rolling median")
    ax.fill_between(median.index, median - 2 * sigma, median + 2 * sigma,
                    color="tab:blue", alpha=0.15, label="±2 sigma")
    ax.set(title=f"Transaction pattern: {party}", xlabel="Date", ylabel="Amount (GBP)")
    ax.legend()
    fig.autofmt_xdate()
    slug = re.sub(r"[^a-z0-9]+", "_", party).strip("_") or "counterparty"
    return _save(fig, f"pattern_{slug}.png")


def plot_backtest() -> str:
    folds, holdout = _evaluate(
        _prepare(load_transactions()), _config(), include_comparison=True, include_holdout_comparison=False,
    )
    return _plot_backtest(folds, holdout)


def _plot_backtest(folds, holdout) -> str:
    fig, ax = plt.subplots(figsize=(11, 5))
    series = (
        ("actual", "Actual", "tab:blue", "-"),
        ("balance", "Recurring-only forecast", "tab:orange", "--"),
        ("comparison", "Recurring + non-recurring daily avg (comparison)", "tab:green", "-."),
    )
    for i, window in enumerate([*folds, holdout]):
        balances = window.balances
        for column, label, color, style in series:
            if column not in balances:
                continue
            ax.plot(balances["date"], balances[column], color=color, linestyle=style,
                    label=label if i == 0 else None)
    dates = holdout.balances["date"]
    ax.axvspan(dates.iloc[0], dates.iloc[-1],
               color="tab:gray", alpha=0.12, label="Holdout")
    ax.set(title="Walk-forward backtest: forecast vs actual", xlabel="Test date", ylabel="Balance (GBP)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=2, frameon=False)
    fig.autofmt_xdate()
    return _save(fig, "backtest.png")
