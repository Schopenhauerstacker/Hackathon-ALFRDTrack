"""Thin tool wrappers exposed to the agent. No logic lives in the LLM.

Resolution order per CONTRACT: use the real src/{data,edges,forecast,
backtest,plots}.py when present and working; otherwise fall back to
src/mocks.py so the CLI is demoable before Tasks A/B merge.
"""
from __future__ import annotations

import importlib
import sys

sys.path.insert(0, ".")


def _resolve(name: str):
    try:
        return importlib.import_module(f"src.{name}")
    except Exception:
        return None


_data = _resolve("data")
_edges_mod = _resolve("edges")
_forecast = _resolve("forecast")
_backtest = _resolve("backtest")
_plots = _resolve("plots")

from src import mocks  # noqa: E402

USING_MOCKS = {
    "data": _data is None,
    "edges": _edges_mod is None,
    "forecast": _forecast is None,
    "backtest": _backtest is None,
    "plots": _plots is None,
}

data_mod = _data or mocks
edges_mod = _edges_mod or mocks
forecast_mod = _forecast or mocks
backtest_mod = _backtest or mocks
plots_mod = _plots or mocks


# ------------------------------------------------------------------- data

def load_transactions():
    return data_mod.load_transactions()


# ------------------------------------------------------------------- edges

_EDGES_CACHE: list[dict] | None = None


def get_edges(force: bool = False) -> list[dict]:
    """Cached — the real engine reruns detection+calibration each call,
    which is far too slow to re-invoke on every menu render."""
    global _EDGES_CACHE
    if force or _EDGES_CACHE is None:
        _EDGES_CACHE = edges_mod.get_edges()
    return _EDGES_CACHE


def refresh_edges() -> list[dict]:
    return get_edges(force=True)


def next_edge() -> dict | None:
    open_edges = [e for e in get_edges() if e["status"] == "open"]
    return open_edges[0] if open_edges else None


def explain(edge_id: str) -> dict:
    edge = _get(edge_id)
    tx = load_transactions()
    src = tx[tx["tx_id"].isin(edge["source_tx_ids"])]
    return {
        "edge": edge,
        "transactions": src,
        "stats": edge.get("stats", {}),
        "explanation_facts": edge.get("explanation_facts", []),
    }


def apply_feedback(edge_id: str, verdict: str = None, reason: str = "",
                   exception: dict | None = None, **extra) -> dict:
    global _EDGES_CACHE
    feedback = dict(extra)
    if verdict:
        feedback["verdict"] = verdict
        feedback["reason"] = reason
    if exception:
        feedback["exception"] = exception
    result = edges_mod.apply_feedback(edge_id, feedback)
    _EDGES_CACHE = None          # feedback changes the ranking
    return result


def _get(edge_id: str) -> dict:
    for e in get_edges():
        if e["edge_id"] == edge_id:
            return e
    raise KeyError(f"unknown edge {edge_id}")


# ---------------------------------------------------------------- forecast

def simulate(scenario: list[dict]) -> dict:
    return forecast_mod.simulate(scenario)


def forecast_balance(start_balance=None, days=60, scenario=None):
    return forecast_mod.forecast_balance(start_balance, days, scenario)


# ---------------------------------------------------------------- backtest

def backtest_summary() -> dict:
    """Normalize whichever key shape the backtest module returns."""
    bt = backtest_mod.backtest_summary()
    return {
        "skill_7d": bt.get("skill_7d", bt.get("mean_skill_7d")),
        "flow_hit_rate_2d": bt.get("flow_hit_rate_2d",
                                  bt.get("mean_flow_hit_rate_2d")),
        "n_folds": bt.get("n_folds"),
        "holdout_skill_7d": bt.get("holdout_skill_7d"),
        "n_patterns": bt.get("n_patterns"),
        "n_retired": bt.get("n_retired"),
        **bt,
    }


def run_backtest() -> dict:
    return backtest_mod.run_backtest()


# ------------------------------------------------------------------- plots

def plot_pattern(counterparty: str) -> str:
    return plots_mod.plot_pattern(counterparty)


def plot_backtest() -> str:
    return plots_mod.plot_backtest()


# ------------------------------------------------------------------ drafts

def draft_message(edge_id: str, tone: str = "whatsapp") -> dict:
    """Deterministic draft text. Never sends. tone: whatsapp | email."""
    edge = _get(edge_id)
    first = edge["explanation_facts"][0] if edge.get("explanation_facts") else ""
    cp = edge["counterparty"]

    if edge["type"] == "duplicate":
        q = f"Was this an error, or two separate orders?"
        action = "If it's a duplicate, I'll draft a refund request to the supplier."
    elif edge["type"] == "price_increase":
        q = "Did they flag a price change, or should we query the invoice?"
        action = "If unagreed, I'll draft a query to the supplier referencing the H2 price list."
    elif edge["type"] == "client_drift":
        q = "Anything changed with them, or do you want a payment reminder sent?"
        action = "I can draft a polite reminder referencing the 30-day terms."
    elif edge["type"] == "cash_chain_risk":
        q = "Want me to flag it to Fiona, or draft a heads-up about cover for the payment?"
        action = "I can draft a note that this outflow depends on money still due in."
    else:
        q = "Do you know if the payment is on its way?"
        action = "I can draft a short check-in to send them."

    if tone == "email":
        subject = f"{cp}: {'payment query' if edge['type'] != 'client_drift' else 'payment timing'}"
        body = (
            f"Hi Maya,\n\nFlagging something on {cp}.\n\n{first}\n\n{q}\n\n{action}\n\n"
            f"— your treasury agent (draft, awaiting Fiona's approval)"
        )
        return {"channel": "email", "subject": subject, "body": body,
                "edge_id": edge_id, "awaiting_approval": True}

    body = f"Hi Maya — quick one on {cp}. {first} {q}"
    return {"channel": "whatsapp", "body": body, "edge_id": edge_id,
            "awaiting_approval": True}
