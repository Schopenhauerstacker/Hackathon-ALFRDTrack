"""Standalone preview of every UI component with realistic fake data.

Run: streamlit run demo_ui.py
"""

import pandas as pd
import streamlit as st

from src.ui_components import (
    inject_css, render_alert_inbox, render_cash_ladder, render_draft,
    render_edge_detail, render_header_metrics,
)

st.set_page_config(page_title="Treasury Agent", page_icon="💷", layout="wide")
inject_css()

TRANSACTIONS = pd.DataFrame([
    ("tx_0412", "2026-10-14", -4898.59, "MERIDIAN GREEN COFFEE", 212),
    ("tx_0467", "2026-11-14", -11377.44, "MERIDIAN GREEN COFFEE", 31),
    ("tx_0418", "2026-10-16", -6347.21, "ALTIPLANO COFFEE", 219),
    ("tx_0471", "2026-11-16", -7785.17, "ALTIPLANO COFFEE", 36),
    ("tx_0301", "2026-09-03", -1240.00, "BRIGHT CLEAN SERVICES", 88),
    ("tx_0302", "2026-09-05", -1240.00, "BRIGHT CLEAN SERVICES", 91),
    ("tx_0350", "2026-09-30", 8600.00, "HARBOUR HOTELS GROUP", 140),
    ("tx_0455", "2026-11-12", 8600.00, "HARBOUR HOTELS GROUP", 22),
    ("tx_0460", "2026-11-13", -2150.00, "SOUTHBANK DAIRY", 25),
    ("tx_0390", "2026-10-07", -45.00, "BRIXTON MARKET PITCH", 170),
    ("tx_0479", "2026-11-28", 36708.51, "LARKHALL BALANCE", 48),
], columns=["tx_id", "date", "amount", "counterparty", "source_row"])
TRANSACTIONS["date"] = pd.to_datetime(TRANSACTIONS["date"])

EDGES = [
    {"edge_id": "dup_bright_0905", "type": "duplicate", "counterparty": "BRIGHT CLEAN SERVICES",
     "amount_at_stake": 1240.00, "probability": 0.92, "expected_value": 1140.80,
     "source_tx_ids": ["tx_0301", "tx_0302"], "stats": {}, "status": "open",
     "explanation_facts": ["Two payments of £1,240.00 two days apart.",
                           "The median interval for this supplier is 30 days."]},
    {"edge_id": "price_altiplano", "type": "price_increase", "counterparty": "ALTIPLANO COFFEE",
     "amount_at_stake": 4104.00, "probability": 0.80, "expected_value": 3283.20,
     "source_tx_ids": ["tx_0418", "tx_0471"], "stats": {}, "status": "open",
     "explanation_facts": ["ACT-2026-1016 bills $9.00/kg versus $8.75/kg on ACT-2026-0918.",
                           "Annualized unit-price stake: $0.25/kg × 1,140 kg/month × £0.756/USD × 12 = £4,104.00.",
                           "ACT-2026-1016: 600 kg quoted, 1,140 kg billed ($4,860.00 more); "
                           "quantity billed exceeds quantity quoted, check with supplier."]},
    {"edge_id": "drift_harbour", "type": "client_drift", "counterparty": "HARBOUR HOTELS GROUP",
     "amount_at_stake": 8600.00, "probability": 0.67, "expected_value": 5762.00,
     "source_tx_ids": ["tx_0350", "tx_0455"], "stats": {}, "status": "open",
     "explanation_facts": ["Payment delay rose from 3 to 12 days after invoice.",
                           "CUSUM crossed the threshold of 4.0 on 2026-11-12."]},
    {"edge_id": "combined_dairy", "type": "combined_drift", "counterparty": "SOUTHBANK DAIRY",
     "amount_at_stake": 2580.00, "probability": 0.55, "expected_value": 1419.00,
     "source_tx_ids": ["tx_0460"], "stats": {}, "status": "confirmed",
     "explanation_facts": ["Amount up 9.2% and payment interval shortened from 30 to 24 days."]},
    {"edge_id": "chain_harbour_dairy", "type": "cash_chain_risk", "counterparty": "SOUTHBANK DAIRY",
     "amount_at_stake": 2150.00, "calibration_status": "insufficient data",
     "source_tx_ids": ["tx_0455", "tx_0460"], "stats": {}, "status": "open",
     "explanation_facts": ["Southbank Dairy is usually paid within 1 day of Harbour Hotels receipts.",
                           "Harbour Hotels is now paying 12 days late."]},
    {"edge_id": "idle_main", "type": "idle_cash", "counterparty": "Main current account",
     "amount_at_stake": 412.35, "probability": 0.95, "expected_value": 391.73,
     "source_tx_ids": ["tx_0479"], "stats": {}, "status": "open",
     "explanation_facts": ["£22,400.00 has stayed above the buffer for 90 days."]},
    {"edge_id": "break_brixton", "type": "pattern_break", "counterparty": "BRIXTON MARKET PITCH",
     "amount_at_stake": 45.00, "probability": 0.41, "expected_value": 18.45,
     "source_tx_ids": ["tx_0390"], "stats": {}, "status": "open",
     "explanation_facts": ["Weekly £45.00 payment missing in week 41."]},
    {"edge_id": "price_meridian", "type": "price_increase", "counterparty": "MERIDIAN GREEN COFFEE",
     "amount_at_stake": 0.0, "probability": 0.0, "expected_value": 0.0,
     "source_tx_ids": ["tx_0412", "tx_0467"], "stats": {}, "status": "dismissed",
     "explanation_facts": ["Rejected after invoice verification: volume changed from 648 to 1,500 kg "
                           "at a constant $10.00/kg (volume, not price)."]},
]

BACKTEST = {"mean": {"skill_7d": 0.31, "flow_hit_rate_2d": 0.84}, "holdout": {"skill_7d": 0.27}}

CASH_LADDER = {
    "currency": "GBP",
    "rungs": [
        {"horizon_days": 90, "amount": 15000.00, "rate": 0.0425},
        {"horizon_days": 30, "amount": 5000.00, "rate": 0.0400},
        {"horizon_days": 7, "amount": 2400.00, "rate": 0.0380},
    ],
    "buffer": 14250.00,
    "buffer_method": "0.5 × average monthly outflow, config.yaml",
}

DRAFT = """Subject: Invoice ACT-2026-1016, quantity check

Hello Altiplano team,

Your email of 16 October quoted 600 kg, but invoice ACT-2026-1016 bills 1,140 kg at $9.00/kg.
Could you confirm the quantity shipped and send the delivery note?

Kind regards,
Larkhall Finance"""

if "selected_edge" not in st.session_state:
    st.session_state.selected_edge = "price_altiplano"


def on_discuss(edge_id: str) -> None:
    st.session_state.selected_edge = edge_id


st.markdown("### Treasury Agent")
st.caption("Larkhall · bank feed June to November 2026 · demo data")
render_header_metrics(EDGES, BACKTEST)
st.write("")

left, right = st.columns([0.35, 0.65], gap="large")
with left:
    st.markdown("#### Alert inbox")
    with st.container(height=720, border=False):
        render_alert_inbox(EDGES, on_discuss)

with right:
    st.markdown("#### Conversation")
    edge = next(e for e in EDGES if e["edge_id"] == st.session_state.selected_edge)
    with st.container(height=720, border=False):
        with st.chat_message("assistant", avatar=":material/smart_toy:"):
            st.markdown("**Altiplano Coffee** now bills **\\$9.00/kg** versus \\$8.75/kg a month ago, "
                        "worth **£4,104.00** a year. The October invoice also bills 1,140 kg when the "
                        "email quoted 600 kg. Should I draft a query to the supplier?")
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(f"Tell me about alert {edge['edge_id']}")
        with st.chat_message("assistant", avatar=":material/smart_toy:"):
            st.markdown(f"Here is the evidence for **{edge['counterparty']}**:")
            render_edge_detail(edge, TRANSACTIONS)
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown("Yes, draft it. And what should we do with the idle cash?")
        with st.chat_message("assistant", avatar=":material/smart_toy:"):
            st.markdown("Draft below. It is not sent.")
            render_draft(DRAFT)
            st.markdown("Cash above the buffer can be laddered by term:")
            render_cash_ladder(CASH_LADDER)
    st.chat_input("Ask the agent…", disabled=True)
