"""Mock implementations matching CONTRACT.md interfaces.

Used until Tasks A and B land. src/tools.py imports real modules first and
falls back here. Everything returns contract-shaped data so the swap is free.
"""
from __future__ import annotations

import json
import math
import os
from datetime import date, timedelta

import pandas as pd

# mock feedback lives separately — the real engine owns data/feedback.json
# and expects {"verdicts": {}, "exceptions": [], "intervals": {}}
FEEDBACK_PATH = os.path.join("outputs", "mock_feedback.json")

# ---------------------------------------------------------------- transactions


def _mock_transactions() -> pd.DataFrame:
    rows = [
        # Brewline Equipment: the duplicate pair (edge E-001)
        ("2026-09-12", -414.00, "Brewline Equipment", "BREWLINE EQUIPMENT BE-4102", "lar-bank-202609-0014"),
        ("2026-10-11", -396.00, "Brewline Equipment", "BREWLINE EQUIPMENT BE-4198", "lar-bank-202610-0007"),
        ("2026-11-03", -414.00, "Brewline Equipment", "BREWLINE EQUIPMENT BE-4289", "lar-bank-202611-0003"),
        ("2026-11-06", -414.00, "Brewline Equipment", "BREWLINE EQUIPMENT BE-4310", "lar-bank-202611-0009"),
        # Pressmark Packaging: creeping unit price (edge E-002)
        ("2026-09-05", -1852.00, "Pressmark Packaging", "PRESSMARK PACKAGING PP-2281", "lar-bank-202609-0002"),
        ("2026-10-06", -1863.00, "Pressmark Packaging", "PRESSMARK PACKAGING PP-2350", "lar-bank-202610-0004"),
        ("2026-11-05", -2001.00, "Pressmark Packaging", "PRESSMARK PACKAGING PP-2419", "lar-bank-202611-0006"),
        # Nunhead Steam cafe: 30-day terms, paying later each month (edge E-003)
        ("2026-09-08", 1050.00, "Nunhead Steam", "NUNHEAD STEAM LCR-1210", "lar-bank-202609-0008"),
        ("2026-10-14", 1120.00, "Nunhead Steam", "NUNHEAD STEAM LCR-1232", "lar-bank-202610-0011"),
        ("2026-11-19", 980.00, "Nunhead Steam", "NUNHEAD STEAM LCR-1251", "lar-bank-202611-0015"),
        # Halfmoon Coffee Bar USD monthly invoice: expected ~28th, missing (edge E-004)
        ("2026-09-29", 2140.00, "Halfmoon Coffee Bar", "HALFMOON COFFEE LCR-1220 USD", "lar-bank-202609-0021"),
        ("2026-10-28", 2210.00, "Halfmoon Coffee Bar", "HALFMOON COFFEE LCR-1246 USD", "lar-bank-202610-0019"),
        # Recurring baseline for the forecast
        ("2026-09-01", -2200.00, "Stockwell Arches", "STOCKWELL ARCHES RENT", "lar-bank-202609-0001"),
        ("2026-10-01", -2200.00, "Stockwell Arches", "STOCKWELL ARCHES RENT", "lar-bank-202610-0001"),
        ("2026-11-01", -2200.00, "Stockwell Arches", "STOCKWELL ARCHES RENT", "lar-bank-202611-0001"),
        ("2026-09-15", -600.00, "Alderway Business Finance", "ALDERWAY LOAN ABF-2024-08192", "lar-bank-202609-0012"),
        ("2026-10-15", -600.00, "Alderway Business Finance", "ALDERWAY LOAN ABF-2024-08192", "lar-bank-202610-0013"),
        ("2026-11-15", -600.00, "Alderway Business Finance", "ALDERWAY LOAN ABF-2024-08192", "lar-bank-202611-0013"),
        ("2026-09-28", -3180.00, "Payloom Payroll", "PAYLOOM PAYROLL SEP", "lar-bank-202609-0019"),
        ("2026-10-28", -3180.00, "Payloom Payroll", "PAYLOOM PAYROLL OCT", "lar-bank-202610-0021"),
        ("2026-11-27", -3180.00, "Payloom Payroll", "PAYLOOM PAYROLL NOV", "lar-bank-202611-0020"),
    ]
    df = pd.DataFrame(
        [(d, a, cp, desc, tid) for d, a, cp, desc, tid in rows],
        columns=["date", "amount", "counterparty", "description", "tx_id"],
    )
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    df["balance"] = 24000.0 + df["amount"].cumsum()
    return df


_TRANSACTIONS = _mock_transactions()


def load_transactions() -> pd.DataFrame:
    return _TRANSACTIONS.copy()


# ---------------------------------------------------------------- edges

def _build_edges() -> list[dict]:
    return [
    {
        "edge_id": "E-001",
        "type": "duplicate",
        "counterparty": "Brewline Equipment",
        "amount_at_stake": 414.00,
        "probability": 0.87,
        "expected_value": 360.18,
        "source_tx_ids": ["lar-bank-202611-0003", "lar-bank-202611-0009"],
        "stats": {
            "median_interval_days": 30, "sigma_eff_days": 2.1,
            "observed_gap_days": 3, "min_median_interval_days": 20,
            "n_prior_payments": 5,
        },
        "explanation_facts": [
            "Two payments of GBP 414.00 to Brewline Equipment, 3 and 6 November 2026.",
            "Median interval for this supplier is 30 days; 5 prior payments never came within 20 days of each other.",
            "Amounts match to the penny and both reference invoice numbers BE-4289 and BE-4310.",
        ],
        "status": "open",
    },
    {
        "edge_id": "E-002",
        "type": "price_increase",
        "counterparty": "Pressmark Packaging",
        "amount_at_stake": 552.00,
        "probability": 0.78,
        "expected_value": 430.56,
        "source_tx_ids": ["lar-bank-202609-0002", "lar-bank-202610-0004", "lar-bank-202611-0006"],
        "stats": {
            "sep_total": 1852.00, "oct_total": 1863.00, "nov_total": 2001.00,
            "increase_pct": 0.074, "agreed_price_list": "Pressmark_Price_List_2026_H2",
        },
        "explanation_facts": [
            "November payment is 7.4% above the September baseline for the same basket.",
            "Agreed H2 price list on file shows no price change for items ordered.",
            "Increase exceeds the configured threshold of 5.0%.",
        ],
        "status": "open",
    },
    {
        "edge_id": "E-003",
        "type": "client_drift",
        "counterparty": "Nunhead Steam",
        "amount_at_stake": 3150.00,
        "probability": 0.64,
        "expected_value": 2016.00,
        "source_tx_ids": ["lar-bank-202609-0008", "lar-bank-202610-0011", "lar-bank-202611-0015"],
        "stats": {
            "days_late_series": [4, 9, 13], "terms_days": 30,
            "cusum": 5.1, "cusum_threshold": 4,
            "exposure_gbp": 3150.00,
        },
        "explanation_facts": [
            "Nunhead Steam paid 4, then 9, then 13 days late over three invoices on 30-day terms.",
            "CUSUM drift 5.1 exceeds threshold 4: this is a trend, not noise.",
            "GBP 3,150.00 currently outstanding across open invoices.",
        ],
        "status": "open",
    },
    {
        "edge_id": "E-004",
        "type": "pattern_break",
        "counterparty": "Halfmoon Coffee Bar",
        "amount_at_stake": 2210.00,
        "probability": 0.55,
        "expected_value": 1215.50,
        "source_tx_ids": ["lar-bank-202609-0021", "lar-bank-202610-0019"],
        "stats": {
            "median_interval_days": 29, "sigma_eff_days": 1.4,
            "days_since_last": 34, "z": 2.3,
        },
        "explanation_facts": [
            "Halfmoon pays monthly on a median 29-day interval; it is now 34 days since the last payment.",
            "Deviation z = 2.3, inside the watch band: pattern is flagged, not yet retired.",
            "November invoice LCR-1273 was issued and shipped per Dashline waybill.",
        ],
        "status": "open",
    },
    ]


_EDGES = _build_edges()


def reset() -> None:
    """Restore pristine mock state (tests, demo resets)."""
    global _EDGES
    _EDGES = _build_edges()


def get_edges() -> list[dict]:
    return sorted(_EDGES, key=lambda e: e["expected_value"], reverse=True)


def apply_feedback(edge_id: str, feedback: dict) -> dict:
    edge = next(e for e in _EDGES if e["edge_id"] == edge_id)
    if "verdict" in feedback:
        edge["status"] = feedback["verdict"]
        if feedback["verdict"] == "confirmed":
            edge["probability"] = min(1.0, edge["probability"] + 0.1)
        else:
            edge["probability"] = max(0.0, edge["probability"] - 0.3)
    if "interval_days" in feedback and "stats" in edge:
        edge["stats"]["median_interval_days"] = feedback["interval_days"]
    edge["expected_value"] = round(edge["probability"] * edge["amount_at_stake"], 2)

    log = []
    if os.path.exists(FEEDBACK_PATH):
        log = json.loads(open(FEEDBACK_PATH).read() or "[]")
    log.append({"edge_id": edge_id, **feedback})
    os.makedirs(os.path.dirname(FEEDBACK_PATH), exist_ok=True)
    with open(FEEDBACK_PATH, "w") as f:
        json.dump(log, f, indent=2)
    return edge


# ---------------------------------------------------------------- forecast


def forecast_balance(start_balance, days, scenario=None) -> pd.DataFrame:
    tx = load_transactions()
    start_balance = (
        float(tx["balance"].iloc[-1]) if start_balance is None else float(start_balance)
    )
    start = date(2026, 12, 1)
    recurring = [
        (1, -2200.00, "Stockwell Arches"),
        (15, -600.00, "Alderway Business Finance"),
        (28, -3180.00, "Payloom Payroll"),
        (8, 1050.00, "Nunhead Steam"),
        (28, 2210.00, "Halfmoon Coffee Bar"),
        (5, 1900.00, "Stripe payouts (weekly avg)"),
    ]
    delays, removed, one_offs = {}, set(), []
    for item in scenario or []:
        if "delay" in item:
            delays[item["delay"]["counterparty"]] = item["delay"]["days"]
        elif "remove" in item:
            removed.add(item["remove"]["counterparty"])
        elif "one_off" in item:
            one_offs.append(item["one_off"])

    rows, bal = [], start_balance
    for i in range(days):
        d = start + timedelta(days=i)
        for day, amt, cp in recurring:
            eff = (day + delays.get(cp, 0) - 1) % 28 + 1
            if eff == d.day and cp not in removed:
                bal += amt
        for o in one_offs:
            if o["date"] == str(d):
                bal += o["amount"]
        rows.append({"date": str(d), "balance": round(bal, 2)})
    return pd.DataFrame(rows)


def simulate(scenario: list[dict]) -> dict:
    fc = forecast_balance(None, 60, scenario)
    buffer = 2600.0
    min_i = fc["balance"].idxmin()
    return {
        "min_balance": float(fc.loc[min_i, "balance"]),
        "min_date": fc.loc[min_i, "date"],
        "days_below_buffer": int((fc["balance"] < buffer).sum()),
        "buffer": buffer,
    }


# ---------------------------------------------------------------- backtest


def backtest_summary() -> dict:
    return {
        "skill_7d": 0.71,
        "flow_hit_rate_2d": 0.83,
        "mae_7d_gbp": 412.0,
        "n_patterns": 14,
        "n_retired": 2,
        "train_window": "Jun-Aug 2026",
        "test_window": "Sep-Nov 2026",
    }


def run_backtest() -> dict:
    fold = {
        "train_start": "2026-06-01", "train_end": "2026-08-31",
        "test_start": "2026-09-01", "test_end": "2026-11-30",
        "mae_1d": 96.0, "mae_7d": 412.0, "mae_14d": 880.0,
        "skill_1d": 0.42, "skill_7d": 0.71, "skill_14d": 0.55,
        "flow_hit_rate_2d": 0.83, "n_patterns": 14, "n_retired": 2,
    }
    return {"folds": [fold], "mean": fold, "std": {k: 0 for k in fold}, "holdout": fold}


# ---------------------------------------------------------------- plots


def plot_pattern(counterparty: str) -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    try:
        from src import data as _realdata
        tx = _realdata.load_transactions()
    except Exception:
        tx = load_transactions()
    sub = tx[tx["counterparty"] == counterparty]
    if sub.empty:
        sub = tx.head(12)          # still produce a chart, never crash
    y = sub["amount"].to_numpy()
    x = np.arange(len(y))
    med = float(np.median(y)) if len(y) else 0.0
    mad = float(np.median(np.abs(y - med))) * 1.4826 if len(y) else 1.0
    band = max(mad, abs(med) * 0.02, 1.0)

    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(x, y, "o-", label="payments")
    ax.axhline(med, color="gray", ls="--", lw=1, label=f"median {med:.2f}")
    ax.fill_between([x.min() - 0.5, x.max() + 0.5],
                    med - 2 * band, med + 2 * band, alpha=0.15, color="gray")
    ax.set_title(f"{counterparty} — payment pattern")
    ax.set_xlabel("observation #")
    ax.set_ylabel("GBP")
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()
    os.makedirs(os.path.join("outputs", "charts"), exist_ok=True)
    path = os.path.join("outputs", "charts",
                      f"pattern_{counterparty.lower().replace(' ', '_')}.png")
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_backtest() -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    rng = np.random.default_rng(7)
    x = np.arange(60)
    actual = 20000 + np.cumsum(rng.normal(20, 400, 60))
    forecast = 20000 + np.cumsum(np.full(60, 25.0))

    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(x, actual, label="actual balance")
    ax.plot(x, forecast, label="forecast", ls="--")
    ax.axhline(2600, color="red", ls=":", lw=1, label="buffer")
    ax.set_title("Backtest — forecast vs actual (Sep-Nov 2026)")
    ax.set_xlabel("days")
    ax.set_ylabel("GBP")
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()
    os.makedirs(os.path.join("outputs", "charts"), exist_ok=True)
    path = os.path.join("outputs", "charts", "backtest.png")
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path
