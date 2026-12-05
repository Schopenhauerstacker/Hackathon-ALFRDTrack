"""Reusable Streamlit UI components for the treasury agent."""

from __future__ import annotations

import html
import math
import os
from typing import Callable, Iterable

import pandas as pd
import streamlit as st

SECTIONS = [
    ("Money lost", ("duplicate", "price_increase")),
    ("Money at risk", ("client_drift", "combined_drift", "cash_chain_risk")),
    ("Money not working", ("idle_cash",)),
    ("Pattern breaks", ("pattern_break",)),
]

TYPE_STYLES = {
    "duplicate": ("Duplicate", "#F87171"),
    "price_increase": ("Price increase", "#FB923C"),
    "client_drift": ("Client drift", "#FBBF24"),
    "combined_drift": ("Combined drift", "#F59E0B"),
    "cash_chain_risk": ("Cash chain risk", "#E879F9"),
    "idle_cash": ("Idle cash", "#38BDF8"),
    "pattern_break": ("Pattern break", "#A78BFA"),
}

STATUS_STYLES = {
    "open": "#14B8A6",
    "confirmed": "#22C55E",
    "dismissed": "#64748B",
}

CURRENCY_SYMBOLS = {"GBP": "£", "USD": "$", "EUR": "€"}

_CSS = """
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 2rem;}
.ta-metric {background: #13263F; border: 1px solid #1F3A5C; border-radius: 12px;
  padding: 14px 18px; height: 100%;}
.ta-metric-label {color: #8FA3BF; font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.06em; margin-bottom: 4px;}
.ta-metric-value {color: #E6EDF3; font-size: 1.65rem; font-weight: 650; line-height: 1.2;}
.ta-metric-value.accent {color: #2DD4BF;}
.ta-metric-sub {color: #6B819E; font-size: 0.75rem; margin-top: 2px;}
.ta-section {display: flex; align-items: center; gap: 8px; margin: 14px 0 6px 0;
  color: #C9D6E5; font-weight: 600; font-size: 0.95rem;}
.ta-count {background: #1F3A5C; color: #E6EDF3; border-radius: 999px; padding: 0 9px;
  font-size: 0.75rem; font-weight: 600;}
.ta-badge {display: inline-block; border-radius: 6px; padding: 1px 8px; font-size: 0.72rem;
  font-weight: 600; color: #0B1A2E; margin-right: 6px;}
.ta-chip {display: inline-block; border-radius: 999px; padding: 0 8px; font-size: 0.70rem;
  font-weight: 600; border: 1px solid currentColor; margin-right: 5px; line-height: 1.6;}
.ta-chip.amber {color: #FBBF24;}
.ta-chip.muted {color: #94A3B8;}
.ta-card-title {color: #E6EDF3; font-weight: 600; font-size: 0.95rem; margin: 4px 0 0 0;}
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stMarkdownContainer"] p {margin-bottom: 0;}
.ta-card-amount {color: #2DD4BF; font-weight: 650; font-size: 1.05rem;}
.ta-card-amount-label {color: #6B819E; font-size: 0.72rem;}
.ta-bar {background: #1F3A5C; border-radius: 999px; height: 6px; width: 100%; margin-top: 3px;}
.ta-bar > div {background: #14B8A6; border-radius: 999px; height: 6px;}
.ta-conf-label {color: #8FA3BF; font-size: 0.72rem;}
.ta-chips {margin-top: 6px;}
.ta-rejected {color: #94A3B8; font-size: 0.85rem; padding: 6px 0;
  border-bottom: 1px solid #1F3A5C;}
.ta-rejected b {color: #C9D6E5;}
.ta-draft {border: 1px solid #14B8A6; border-radius: 10px; background: #0F2238;
  padding: 14px 16px; font-size: 0.9rem; color: #E6EDF3; line-height: 1.5;}
.ta-draft-label {display: inline-block; background: #3B2F0B; color: #FBBF24;
  border: 1px solid #FBBF24; border-radius: 999px; padding: 0 10px; font-size: 0.72rem;
  font-weight: 600; margin-bottom: 8px;}
.ta-ladder-row {display: grid; grid-template-columns: 70px 1fr 120px 110px; gap: 10px;
  align-items: center; margin: 6px 0; font-size: 0.86rem;}
.ta-ladder-bar {background: #1F3A5C; border-radius: 6px; height: 18px;}
.ta-ladder-bar > div {background: linear-gradient(90deg, #0D9488, #2DD4BF);
  border-radius: 6px; height: 18px;}
.ta-ladder-head {color: #8FA3BF; font-size: 0.72rem; text-transform: uppercase;
  letter-spacing: 0.05em;}
.ta-note {color: #8FA3BF; font-size: 0.78rem; font-style: italic; margin-top: 8px;}
.ta-facts li {margin-bottom: 4px;}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def _num(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) or math.isinf(number) else number


def format_money(value, currency: str = "GBP") -> str:
    number = _num(value)
    if number is None:
        return "n/a"
    symbol = CURRENCY_SYMBOLS.get((currency or "GBP").upper())
    sign = "-" if number < 0 else ""
    if symbol is None:
        return f"{sign}{abs(number):,.2f} {currency}"
    return f"{sign}{symbol}{abs(number):,.2f}"


def _esc(text) -> str:
    return html.escape(str(text if text is not None else "")).replace("$", "&#36;")


def _edge_currency(edge: dict) -> str:
    return edge.get("currency") or (edge.get("stats") or {}).get("currency") or "GBP"


def _is_insufficient(edge: dict) -> bool:
    return (edge.get("calibration_status") == "insufficient data"
            or edge.get("label") == "insufficient data"
            or _num(edge.get("probability")) is None)


def _has_quantity_issue(edge: dict) -> bool:
    for fact in edge.get("explanation_facts") or []:
        text = str(fact).lower()
        if "quantity" in text and any(k in text for k in ("mismatch", "exceeds", "quoted", "differs")):
            return True
    return False


def _sort_value(edge: dict) -> float:
    return _num(edge.get("expected_value")) or _num(edge.get("amount_at_stake")) or 0.0


def _find_metric(summary, keys: Iterable[str]):
    if not isinstance(summary, dict):
        return None
    for scope in (summary, summary.get("mean"), summary.get("holdout"), summary.get("headline")):
        if isinstance(scope, dict):
            for key in keys:
                if _num(scope.get(key)) is not None:
                    return _num(scope[key])
    return None


def _pct(value) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%" if abs(value) <= 1 else f"{value:.1f}%"


def _metric_card(label: str, value: str, sub: str = "", accent: bool = False) -> str:
    cls = "ta-metric-value accent" if accent else "ta-metric-value"
    return (f'<div class="ta-metric"><div class="ta-metric-label">{_esc(label)}</div>'
            f'<div class="{cls}">{_esc(value)}</div><div class="ta-metric-sub">{_esc(sub)}</div></div>')


def render_header_metrics(edges, backtest_summary, headline_total=None) -> None:
    edges = edges or []
    open_edges = [e for e in edges if e.get("status", "open") == "open"]
    if _num(headline_total) is not None:
        total = _num(headline_total)
    else:
        total = sum(_num(e.get("expected_value")) or 0.0 for e in open_edges)
    hit_rate = _find_metric(backtest_summary, ("flow_hit_rate", "flow_hit_rate_2d", "hit_rate"))
    skill = _find_metric(backtest_summary, ("skill_7d", "forecast_skill_7d", "skill_7"))
    cards = [
        _metric_card("Total at stake", format_money(total), "expected value, open alerts", accent=True),
        _metric_card("Open alerts", str(len(open_edges)), f"{len(edges)} detected in total"),
        _metric_card("Flow hit rate", _pct(hit_rate), "payments predicted within tolerance"),
        _metric_card("Forecast skill (7d)",
                     "n/a" if skill is None else f"{skill:+.2f}", "vs naive baseline, walk-forward"),
    ]
    for col, card in zip(st.columns(4), cards):
        col.markdown(card, unsafe_allow_html=True)


def _type_badge(edge_type: str) -> str:
    label, color = TYPE_STYLES.get(edge_type, (str(edge_type).replace("_", " ").title(), "#94A3B8"))
    return f'<span class="ta-badge" style="background:{color}">{_esc(label)}</span>'


def _status_chip(status: str) -> str:
    color = STATUS_STYLES.get(status, "#94A3B8")
    return f'<span class="ta-chip" style="color:{color}">{_esc(status)}</span>'


def _alert_card(edge: dict, on_discuss: Callable[[str], None], key_prefix: str) -> None:
    currency = _edge_currency(edge)
    with st.container(border=True):
        chips = [_status_chip(edge.get("status", "open"))]
        if _is_insufficient(edge):
            chips.append('<span class="ta-chip muted">insufficient data</span>')
            confidence = ""
        else:
            p = max(0.0, min(1.0, _num(edge.get("probability")) or 0.0))
            confidence = (f'<div class="ta-conf-label">Confidence {p * 100:.0f}%</div>'
                          f'<div class="ta-bar"><div style="width:{p * 100:.0f}%"></div></div>')
        if _has_quantity_issue(edge):
            chips.append('<span class="ta-chip amber">Quantity check</span>')
        info, action = st.columns([0.68, 0.32], vertical_alignment="center")
        info.markdown(
            f'{_type_badge(edge.get("type", ""))}'
            f'<div class="ta-card-title">{_esc(edge.get("counterparty", "Unknown"))}</div>'
            f'<span class="ta-card-amount">{_esc(format_money(edge.get("amount_at_stake"), currency))}</span> '
            f'<span class="ta-card-amount-label">at stake</span>',
            unsafe_allow_html=True,
        )
        edge_id = str(edge.get("edge_id", ""))
        action.button("Discuss", key=f"{key_prefix}_discuss_{edge_id}", on_click=on_discuss,
                      args=(edge_id,), type="primary", width="stretch")
        st.markdown(f'{confidence}<div class="ta-chips">{"".join(chips)}</div>', unsafe_allow_html=True)


def render_alert_inbox(edges, on_discuss: Callable[[str], None], key_prefix: str = "inbox") -> None:
    edges = edges or []
    active = [e for e in edges if e.get("status") != "dismissed"]
    dismissed = [e for e in edges if e.get("status") == "dismissed"]
    for title, types in SECTIONS:
        section = sorted((e for e in active if e.get("type") in types), key=_sort_value, reverse=True)
        if not section:
            continue
        st.markdown(f'<div class="ta-section">{_esc(title)}<span class="ta-count">{len(section)}</span></div>',
                    unsafe_allow_html=True)
        for edge in section:
            _alert_card(edge, on_discuss, key_prefix)
    known = {t for _, types in SECTIONS for t in types}
    other = sorted((e for e in active if e.get("type") not in known), key=_sort_value, reverse=True)
    if other:
        st.markdown(f'<div class="ta-section">Other<span class="ta-count">{len(other)}</span></div>',
                    unsafe_allow_html=True)
        for edge in other:
            _alert_card(edge, on_discuss, key_prefix)
    if dismissed:
        with st.expander(f"Rejected after verification ({len(dismissed)})", expanded=False):
            for edge in dismissed:
                facts = edge.get("explanation_facts") or ["No reason recorded."]
                st.markdown(f'<div class="ta-rejected"><b>{_esc(edge.get("counterparty", "Unknown"))}</b>: '
                            f'{_esc(facts[0])}</div>', unsafe_allow_html=True)


def _find_png(stats: dict) -> str | None:
    if not isinstance(stats, dict):
        return None
    for key in ("plot_path", "chart_path", "pattern_chart", "plot", "chart", "png"):
        value = stats.get(key)
        if isinstance(value, str) and value.lower().endswith(".png") and os.path.exists(value):
            return value
    for value in stats.values():
        if isinstance(value, str) and value.lower().endswith(".png") and os.path.exists(value):
            return value
    return None


def _source_lines(edge: dict, transactions_df) -> pd.DataFrame:
    ids = [str(i) for i in edge.get("source_tx_ids") or []]
    rows_from_stats = {str(r.get("tx_id")): r.get("row") for r in (edge.get("stats") or {}).get("source_rows", [])
                       if isinstance(r, dict)}
    columns = ["id", "source.row", "date", "counterparty", "amount"]
    if transactions_df is None or not isinstance(transactions_df, pd.DataFrame) or "tx_id" not in transactions_df:
        return pd.DataFrame([{"id": i, "source.row": rows_from_stats.get(i), "date": None,
                              "counterparty": None, "amount": None} for i in ids], columns=columns)
    frame = transactions_df[transactions_df["tx_id"].astype(str).isin(ids)].copy()

    def source_row(record):
        if record["tx_id"] in rows_from_stats:
            return rows_from_stats[record["tx_id"]]
        if "source_row" in record and pd.notna(record["source_row"]):
            return record["source_row"]
        source = record.get("source")
        return source.get("row") if isinstance(source, dict) else None

    frame["tx_id"] = frame["tx_id"].astype(str)
    out = pd.DataFrame({
        "id": frame["tx_id"],
        "source.row": [source_row(r) for _, r in frame.iterrows()],
        "date": pd.to_datetime(frame.get("date"), errors="coerce").dt.strftime("%Y-%m-%d")
        if "date" in frame else None,
        "counterparty": frame.get("counterparty"),
        "amount": [format_money(a, _edge_currency(edge)) for a in frame.get("amount", [])],
    }, columns=columns)
    missing = [i for i in ids if i not in set(out["id"])]
    if missing:
        out = pd.concat([out, pd.DataFrame([{"id": i, "source.row": rows_from_stats.get(i)} for i in missing])],
                        ignore_index=True)
    order = {i: n for n, i in enumerate(ids)}
    return out.sort_values("id", key=lambda s: s.map(order)).reset_index(drop=True)


def render_edge_detail(edge: dict, transactions_df) -> None:
    if not edge:
        st.info("No alert selected.")
        return
    facts = edge.get("explanation_facts") or []
    if facts:
        st.markdown('<ul class="ta-facts">' + "".join(f"<li>{_esc(f)}</li>" for f in facts) + "</ul>",
                    unsafe_allow_html=True)
    lines = _source_lines(edge, transactions_df)
    if not lines.empty:
        st.caption("Source lines")
        lines["source.row"] = lines["source.row"].astype("string")
        st.dataframe(lines, hide_index=True, width="stretch")
    png = _find_png(edge.get("stats") or {})
    if png:
        st.image(png, caption=f"Pattern: {edge.get('counterparty', '')}", width="stretch")


def render_draft(text: str) -> None:
    body = "<br>".join(_esc(line) for line in str(text or "").splitlines())
    st.markdown(f'<div class="ta-draft"><span class="ta-draft-label">Awaiting approval, not sent</span>'
                f'<br>{body}</div>', unsafe_allow_html=True)


def _rungs(result: dict) -> list[dict]:
    raw = result.get("rungs") or result.get("ladder") or []
    if isinstance(raw, dict):
        raw = [{"horizon_days": k, **(v if isinstance(v, dict) else {"amount": v})} for k, v in raw.items()]
    rungs = []
    for rung in raw:
        if not isinstance(rung, dict):
            continue
        days = rung.get("horizon_days", rung.get("days", rung.get("term_days")))
        amount = _num(rung.get("amount", rung.get("investable", rung.get("amount_investable"))))
        gain = _num(rung.get("estimated_gain", rung.get("gain", rung.get("expected_gain"))))
        rate = _num(rung.get("rate", rung.get("annual_rate")))
        if gain is None and amount is not None and rate is not None and _num(days) is not None:
            gain = amount * rate * float(days) / 365
        rungs.append({"days": days, "amount": amount, "gain": gain, "rate": rate})
    return sorted(rungs, key=lambda r: -(_num(r["days"]) or 0))


def render_cash_ladder(result: dict) -> None:
    if not isinstance(result, dict):
        st.info("No cash optimisation result available.")
        return
    currency = result.get("currency", "GBP")
    rungs = _rungs(result)
    peak = max([r["amount"] or 0.0 for r in rungs] + [1.0])
    rows = ['<div class="ta-ladder-row ta-ladder-head"><div>Term</div><div>Investable</div>'
            '<div style="text-align:right">Amount</div><div style="text-align:right">Est. gain</div></div>']
    for r in rungs:
        width = 100 * (r["amount"] or 0.0) / peak
        rate = f' <span class="ta-conf-label">@ {r["rate"] * 100:.2f}%</span>' if r["rate"] is not None else ""
        term = f'{int(r["days"])} days' if _num(r["days"]) is not None else _esc(r["days"])
        rows.append(f'<div class="ta-ladder-row"><div>{term}</div>'
                    f'<div class="ta-ladder-bar"><div style="width:{width:.0f}%"></div></div>'
                    f'<div style="text-align:right">{_esc(format_money(r["amount"], currency))}</div>'
                    f'<div style="text-align:right;color:#2DD4BF">{_esc(format_money(r["gain"], currency))}{rate}</div>'
                    f'</div>')
    if not rungs:
        rows.append('<div class="ta-note">No investable amount found above the buffer.</div>')
    total_gain = _num(result.get("total_gain")) or (sum(r["gain"] or 0.0 for r in rungs) if rungs else None)
    buffer = _esc(format_money(result.get("buffer"), currency))
    method = result.get("buffer_method") or result.get("buffer_reason") or "method not reported"
    st.markdown(
        '<div class="ta-metric">' + "".join(rows)
        + f'<div style="margin-top:10px;font-size:0.86rem">Total estimated gain: '
          f'<b style="color:#2DD4BF">{_esc(format_money(total_gain, currency))}</b></div>'
          f'<div style="font-size:0.86rem">Buffer kept: <b>{buffer}</b> '
          f'<span class="ta-conf-label">({_esc(method)})</span></div>'
          '<div class="ta-note">Indicative rate, decision is yours.</div></div>',
        unsafe_allow_html=True,
    )
