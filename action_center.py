"""CFO action center. Every number comes from the engine on the Larkhall bank feed.

Run: streamlit run action_center.py
"""

from __future__ import annotations

import email
import html
import json
import re
from email import policy
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

from src.data import BANK_LINES, load_transactions
from src.edges import apply_feedback, get_edges, get_insufficient_data_edges

ROOT = Path(__file__).resolve().parent
PACK = ROOT / "keane-keith-pack"
EMAIL_DIRS = [PACK / "clients" / "larkhall" / "email", PACK / "worked-examples" / "larkhall" / "email"]
BILL_DIRS = [PACK / "clients" / "larkhall" / "bills", PACK / "worked-examples" / "larkhall" / "bills"]
QTY_FACT = re.compile(r"^(?P<ref>[A-Z]+-\d{4}-\d{4}): (?P<quoted>[\d,]+) kg quoted, (?P<billed>[\d,]+) kg billed "
                      r"\(\$(?P<diff>[\d,.]+) more\)")

st.set_page_config(page_title="Larkhall action center", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.8rem; max-width: 1400px;}
.ac-top {color:#6B7280; font-size:0.9rem;}
.ac-headline {font-size:2rem; font-weight:700; color:#111827; margin:0.2rem 0 0.2rem 0;}
.ac-sub {color:#374151; font-size:1.02rem; margin-bottom:1rem;}
.ac-tile {border:1px solid #E5E7EB; border-radius:12px; padding:14px 16px; background:#FFFFFF;}
.ac-tile-label {color:#6B7280; font-size:0.8rem;}
.ac-tile-value {color:#111827; font-size:1.5rem; font-weight:650;}
.ac-tile-sub {color:#9CA3AF; font-size:0.75rem;}
.ac-kicker {color:#2563EB; font-size:0.78rem; font-weight:600; text-transform:uppercase; letter-spacing:0.06em;}
.ac-title {font-size:1.35rem; font-weight:650; color:#111827;}
.ac-amount {font-size:1.35rem; font-weight:650; color:#111827; text-align:right;}
.ac-amount-sub {font-size:0.75rem; color:#6B7280; text-align:right;}
.ac-box {border:1px solid #E5E7EB; border-radius:10px; padding:12px 14px; background:#F9FAFB; min-height:118px;}
.ac-box.amber {border-color:#F59E0B; background:#FFFBEB;}
.ac-box-label {font-size:0.72rem; color:#6B7280; text-transform:uppercase; letter-spacing:0.05em;}
.ac-box-main {font-size:1.05rem; font-weight:600; color:#111827; margin:2px 0;}
.ac-box-sub {font-size:0.8rem; color:#4B5563;}
.ac-arrow {text-align:center; font-size:1.4rem; color:#9CA3AF; padding-top:38px;}
.ac-caution {color:#92400E; font-size:0.86rem; margin-top:8px;}
.ac-facts {color:#374151; font-size:0.92rem;}
.ac-draft {border:1px solid #2563EB; border-radius:10px; padding:12px 14px; background:#F8FAFF; font-size:0.9rem;}
.ac-draft-label {display:inline-block; background:#FEF3C7; color:#92400E; border-radius:999px; padding:0 10px;
  font-size:0.72rem; font-weight:600; margin-bottom:6px;}
.ac-row-title {font-weight:600; color:#111827;}
.ac-row-detail {color:#6B7280; font-size:0.85rem;}
.ac-row-amount {font-weight:600; color:#111827; text-align:right;}
.ac-cleared {color:#4B5563; font-size:0.92rem; border-top:1px solid #E5E7EB; padding-top:10px; margin-top:16px;}
</style>
""", unsafe_allow_html=True)


def esc(text) -> str:
    return html.escape(str(text)).replace("$", "&#36;")


def gbp(value) -> str:
    return f"{'-' if value < 0 else ''}£{abs(value):,.2f}"


def usd(value) -> str:
    return f"{'-' if value < 0 else ''}${abs(value):,.2f}"


def nice(name: str) -> str:
    return " ".join(w.capitalize() for w in name.split())


def short(name: str) -> str:
    words = nice(name).split()
    return words[0] if words and words[0] not in ("Little", "Tulse", "Pilgrim", "Camberwell") else nice(name)


@st.cache_data(show_spinner="Running the detection engine on the Larkhall bank feed…")
def engine_output(version: int):
    edges = get_edges()
    edges += [e for e in get_insufficient_data_edges() if e["edge_id"] not in {x["edge_id"] for x in edges}]
    return edges, load_transactions()


@st.cache_data
def verified_invoices() -> dict:
    config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    out = {}
    for cp, by_tx in config["detectors"]["price_increase"].get("verified_invoices", {}).items():
        for tx_id, inv in by_tx.items():
            out[inv["reference"]] = {**inv, "counterparty": cp, "bank_tx_id": tx_id}
    return out


@st.cache_data
def bank_record(tx_id: str) -> dict:
    with BANK_LINES.open(encoding="utf-8") as lines:
        for line in lines:
            record = json.loads(line)
            if record["id"] == tx_id:
                return record
    return {}


@st.cache_data
def find_email(reference: str):
    for folder in EMAIL_DIRS:
        for path in sorted(folder.glob("*.eml")):
            msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
            if reference in str(msg["Subject"]):
                body = msg.get_body(preferencelist=("plain",))
                return {"path": str(path.relative_to(ROOT)), "date": msg["Date"], "from": str(msg["From"]),
                        "subject": str(msg["Subject"]), "body": body.get_content() if body else ""}
    return None


def find_bill(reference: str):
    for folder in BILL_DIRS:
        for path in folder.glob(f"*{reference}*.pdf"):
            return path
    return None


def quantity_checks(edge: dict) -> list[dict]:
    checks = []
    for fact in edge.get("explanation_facts", []):
        match = QTY_FACT.match(fact)
        if match:
            checks.append({"reference": match["ref"], "quoted_kg": int(match["quoted"].replace(",", "")),
                           "billed_kg": int(match["billed"].replace(",", "")),
                           "diff_usd": float(match["diff"].replace(",", ""))})
    return checks


def build_actions(edges: list[dict]) -> list[dict]:
    actions = []
    for edge in edges:
        cp, kind, stats = edge["counterparty"], edge["type"], edge["stats"]
        checks = quantity_checks(edge)
        if checks:
            fx = stats.get("settlement_gbp_per_usd") or 0.0
            total_usd = sum(c["diff_usd"] for c in checks)
            n = len(checks)
            actions.append({
                "key": f"qty:{edge['edge_id']}", "edge": edge, "kind": "quantity",
                "title": f"Confirm what {short(cp)} delivered",
                "detail": f"{n} invoice{'s bill' if n > 1 else ' bills'} more kg than the supplier's email quoted",
                "amount_text": usd(total_usd), "amount_sub": "billed above the emailed quote",
                "rank": total_usd * fx, "checks": checks,
            })
        if edge["status"] == "dismissed":
            continue
        stake = edge["amount_at_stake"]
        if kind == "client_drift":
            title = f"Remind {nice(cp)}"
            detail = edge["explanation_facts"][0]
            sub = "typical receipt, now paid late"
        elif kind == "price_increase":
            if checks:
                continue
            title = f"Query {short(cp)}'s cost rise"
            detail = edge["explanation_facts"][0]
            sub = "per year at the new cost"
        elif kind == "pattern_break":
            title = f"Check what changed at {nice(cp)}"
            detail = edge["explanation_facts"][0]
            sub = "usual payment amount"
        elif kind == "duplicate":
            title = f"Recover the duplicate payment to {nice(cp)}"
            detail, sub = edge["explanation_facts"][0], "paid twice"
        elif kind == "cash_chain_risk":
            title = f"Protect cash for {nice(cp)}"
            detail, sub = edge["explanation_facts"][0], "payment at risk"
        elif kind == "idle_cash":
            title = "Put idle cash to work"
            detail, sub = edge["explanation_facts"][0], "estimated gain"
        else:
            title = f"Review {nice(cp)}"
            detail, sub = edge["explanation_facts"][0], "at stake"
        actions.append({"key": edge["edge_id"], "edge": edge, "kind": kind, "title": title, "detail": detail,
                        "amount_text": gbp(stake), "amount_sub": sub,
                        "rank": edge.get("expected_value") or 0.0})
    return sorted(actions, key=lambda a: -a["rank"])


def draft_query(action: dict) -> str:
    cp = nice(action["edge"]["counterparty"])
    lines = [f"Subject: Quantity check on {', '.join(c['reference'] for c in action['checks'])}", "",
             f"Hello {cp} team,", ""]
    for c in action["checks"]:
        inv = verified_invoices().get(c["reference"], {})
        mail = find_email(c["reference"])
        when = f" on {pd.to_datetime(mail['date']).strftime('%d %B %Y')}" if mail else ""
        price = f" at {usd(inv['usd_per_kg'])}/kg" if inv else ""
        lines.append(f"- {c['reference']}: your email{when} quoted {c['quoted_kg']:,} kg, the invoice bills "
                     f"{c['billed_kg']:,} kg{price} ({usd(c['diff_usd'])} more).")
    lines += ["", "Could you confirm the quantity delivered and send the delivery notes? "
              "If the order changed after your email, an updated confirmation is enough.", "",
              "Kind regards,", "Larkhall Coffee finance"]
    return "\n".join(lines)


def draft_reminder(action: dict) -> str:
    edge = action["edge"]
    return "\n".join([f"Subject: Payment reminder", "", f"Hello {nice(edge['counterparty'])},", "",
                      f"{edge['explanation_facts'][0]} Could you confirm when the next payment will be made?",
                      "", "Kind regards,", "Larkhall Coffee finance"])


@st.dialog("Source document", width="large")
def show_source(kind: str, payload: dict):
    if kind == "email":
        st.caption(payload["path"])
        st.markdown(f"**From:** {esc(payload['from'])}  \n**Date:** {esc(payload['date'])}  \n"
                    f"**Subject:** {esc(payload['subject'])}", unsafe_allow_html=True)
        st.text(payload["body"])
    elif kind == "invoice":
        inv = payload["invoice"]
        st.markdown(f"**{inv['reference']}**, {nice(inv['counterparty'])}")
        st.markdown(f"{inv['kg']:,} kg × {usd(inv['usd_per_kg'])}/kg = **{usd(inv['kg'] * inv['usd_per_kg'])}**"
                    .replace("$", "\\$"))
        if payload.get("path"):
            path = Path(payload["path"])
            st.caption(str(path.relative_to(ROOT)))
            st.download_button("Download invoice PDF", path.read_bytes(), file_name=path.name,
                               mime="application/pdf")
    else:
        record = payload["record"]
        st.markdown(f"**Bank line {esc(record.get('id', ''))}**")
        source = record.get("source") or {}
        st.caption(f"{source.get('file', '')}, row {source.get('row', '')}")
        st.dataframe(pd.DataFrame([{k: v for k, v in record.items() if k != "source"}]).astype(str),
                     hide_index=True, width="stretch")


def evidence_trail(action: dict, transactions: pd.DataFrame):
    check = max(action["checks"], key=lambda c: c["diff_usd"])
    ref = check["reference"]
    inv = verified_invoices().get(ref, {})
    mail = find_email(ref)
    record = bank_record(inv["bank_tx_id"]) if inv else {}
    cols = st.columns([1, 0.12, 1, 0.12, 1])
    with cols[0]:
        when = pd.to_datetime(mail["date"]).strftime("%d %b %Y") if mail else "email not found"
        st.markdown(f'<div class="ac-box"><div class="ac-box-label">Supplier email</div>'
                    f'<div class="ac-box-main">{check["quoted_kg"]:,} kg quoted</div>'
                    f'<div class="ac-box-sub">{esc(when)}</div></div>', unsafe_allow_html=True)
        if mail and st.button("Open", key=f"open_mail_{ref}", type="tertiary"):
            show_source("email", mail)
    cols[1].markdown('<div class="ac-arrow">→</div>', unsafe_allow_html=True)
    with cols[2]:
        billed = check["billed_kg"] * inv.get("usd_per_kg", 0.0)
        st.markdown(f'<div class="ac-box amber"><div class="ac-box-label">Invoice {esc(ref)}</div>'
                    f'<div class="ac-box-main">{check["billed_kg"]:,} kg × {esc(usd(inv.get("usd_per_kg", 0)))}/kg</div>'
                    f'<div class="ac-box-sub">= {esc(usd(billed))}, {esc(usd(check["diff_usd"]))} above the quote'
                    f'</div></div>', unsafe_allow_html=True)
        if inv and st.button("Open", key=f"open_inv_{ref}", type="tertiary"):
            show_source("invoice", {"invoice": inv, "path": str(find_bill(ref)) if find_bill(ref) else None})
    cols[3].markdown('<div class="ac-arrow">→</div>', unsafe_allow_html=True)
    with cols[4]:
        source = record.get("source") or {}
        st.markdown(f'<div class="ac-box"><div class="ac-box-label">Bank payment</div>'
                    f'<div class="ac-box-main">{esc(gbp(abs(record.get("amount_gbp", 0))))} paid</div>'
                    f'<div class="ac-box-sub">{esc(record.get("date", ""))} · {esc(record.get("id", ""))} · '
                    f'source.row {esc(source.get("row", ""))}</div></div>', unsafe_allow_html=True)
        if record and st.button("Open", key=f"open_bank_{ref}", type="tertiary"):
            show_source("bank", {"record": record})
    others = [c for c in action["checks"] if c is not check]
    if others:
        st.caption("Also: " + "; ".join(f"{c['reference']}: {c['quoted_kg']:,} kg quoted, {c['billed_kg']:,} kg "
                                        f"billed ({usd(c['diff_usd'])} more)" for c in others).replace("$", "\\$"))
    st.markdown('<div class="ac-caution">Caution: the order may have changed after the email. '
                'Ask before treating this as an overcharge.</div>', unsafe_allow_html=True)


def advance(done_key: str):
    st.session_state.done.add(done_key)
    st.session_state.current = None
    st.session_state.draft = None


def mark_received(action):
    if action["edge"]["status"] != "dismissed" and action["kind"] != "quantity":
        apply_feedback(action["edge"]["edge_id"], {"verdict": "confirmed", "reason": "confirmed by CFO"})
        st.session_state.version += 1
    advance(action["key"])


def dismiss(action, reason):
    if action["edge"]["status"] != "dismissed":
        apply_feedback(action["edge"]["edge_id"], {"verdict": "dismissed", "reason": reason or "dismissed by CFO"})
        st.session_state.version += 1
    advance(action["key"])


for key, default in (("version", 0), ("done", set()), ("current", None), ("draft", None),
                     ("chat_open", False), ("chat", [])):
    st.session_state.setdefault(key, default)

edges, transactions = engine_output(st.session_state.version)
actions = [a for a in build_actions(edges) if a["key"] not in st.session_state.done
           and a["edge"].get("status") != "confirmed"]
if st.session_state.current not in {a["key"] for a in actions}:
    st.session_state.current = actions[0]["key"] if actions else None

late = [e for e in edges if e["type"] == "client_drift" and e["status"] == "open"]
rises = [e for e in edges if e["type"] == "price_increase" and e["status"] == "open"]
dismissed = [e for e in edges if e["status"] == "dismissed"]
all_checks = [c for e in edges for c in quantity_checks(e)]
qty_total = sum(c["diff_usd"] for c in all_checks)
week_of = (transactions["date"].max() - pd.Timedelta(days=transactions["date"].max().weekday())).strftime("%d %B %Y")


def cleared_numbers(edge):
    stats = edge["stats"]
    refs = stats.get("invoice_references", [])
    latest = verified_invoices().get(refs[-1]) if refs else None
    paid = abs(bank_record(latest["bank_tx_id"]).get("amount_gbp", 0.0)) if latest else None
    return stats.get("median_amount"), paid, stats.get("unit_price_usd")


main, side = st.columns([0.68, 0.32], gap="large") if st.session_state.chat_open else (st.container(), None)

with main:
    top_l, top_r = st.columns([0.75, 0.25], vertical_alignment="center")
    top_l.markdown(f'<div class="ac-top">Larkhall · week of {week_of}</div>', unsafe_allow_html=True)
    if top_r.button("Close analyst" if st.session_state.chat_open else "Ask your analyst", type="secondary",
                    width="stretch"):
        st.session_state.chat_open = not st.session_state.chat_open
        st.rerun()

    st.markdown(f'<div class="ac-headline">{len(actions)} things need you this week</div>', unsafe_allow_html=True)
    sentence = (f"{len(all_checks)} supplier invoices bill more coffee than the emailed quote "
                f"({usd(qty_total)} to confirm), and {len(late)} clients are paying later than usual "
                f"({gbp(sum(e['amount_at_stake'] for e in late))} in typical receipts).")
    st.markdown(f'<div class="ac-sub">{esc(sentence)}</div>', unsafe_allow_html=True)

    cleared_value = 0.0
    for e in dismissed:
        median, paid, _ = cleared_numbers(e)
        if median is not None and paid is not None:
            cleared_value += paid - median
    tiles = [
        ("To confirm with suppliers", usd(qty_total), f"{len(all_checks)} invoices, quantity above quote"),
        ("Paid late", gbp(sum(e["amount_at_stake"] for e in late)), f"{len(late)} clients"),
        ("Supplier cost rises", gbp(sum(e["amount_at_stake"] for e in rises)), f"per year, {len(rises)} suppliers"),
        ("False alarms cleared", gbp(cleared_value), f"{len(dismissed)} alert{'s' if len(dismissed) != 1 else ''}"),
    ]
    for col, (label, value, sub) in zip(st.columns(4), tiles):
        col.markdown(f'<div class="ac-tile"><div class="ac-tile-label">{esc(label)}</div>'
                     f'<div class="ac-tile-value">{esc(value)}</div><div class="ac-tile-sub">{esc(sub)}</div></div>',
                     unsafe_allow_html=True)
    st.write("")

    current = next((a for a in actions if a["key"] == st.session_state.current), None)
    if current is None:
        st.success("Nothing left to review this week.")
    else:
        with st.container(border=True):
            st.markdown('<div class="ac-kicker">Now reviewing</div>', unsafe_allow_html=True)
            t, amt = st.columns([0.7, 0.3])
            t.markdown(f'<div class="ac-title">{esc(current["title"])}</div>', unsafe_allow_html=True)
            amt.markdown(f'<div class="ac-amount">{esc(current["amount_text"])}</div>'
                         f'<div class="ac-amount-sub">{esc(current["amount_sub"])}</div>', unsafe_allow_html=True)
            if current["kind"] == "quantity":
                evidence_trail(current, transactions)
            else:
                facts = current["edge"]["explanation_facts"]
                st.markdown('<ul class="ac-facts">' + "".join(f"<li>{esc(f)}</li>" for f in facts) + "</ul>",
                            unsafe_allow_html=True)
                rows = current["edge"]["stats"].get("source_rows", [])
                if rows:
                    with st.expander(f"Source bank lines ({len(rows)})"):
                        table = transactions[transactions["tx_id"].isin([r["tx_id"] for r in rows])]
                        st.dataframe(pd.DataFrame({
                            "id": table["tx_id"], "source.row": table["source_row"].astype(str),
                            "date": table["date"].dt.strftime("%Y-%m-%d"),
                            "description": table["description"],
                            "amount": table["amount"].map(gbp)}), hide_index=True, width="stretch")

            label = {"quantity": "Send quantity query", "client_drift": "Draft reminder"}.get(current["kind"],
                                                                                           "Draft query")
            b1, b2, b3 = st.columns(3)
            if b1.button(label, type="primary", width="stretch", key=f"draft_{current['key']}"):
                st.session_state.draft = (current["key"], draft_query(current) if current["kind"] == "quantity"
                                          else draft_reminder(current))
            if b2.button("Mark as received" if current["kind"] == "quantity" else "Confirm",
                         width="stretch", key=f"ok_{current['key']}"):
                mark_received(current)
                st.rerun()
            with b3.popover("Dismiss with reason", width="stretch"):
                reason = st.text_input("Reason", key=f"reason_{current['key']}")
                if st.button("Dismiss", key=f"dismiss_{current['key']}", disabled=not reason.strip()):
                    dismiss(current, reason.strip())
                    st.rerun()
            if st.session_state.draft and st.session_state.draft[0] == current["key"]:
                body = "<br>".join(esc(line) for line in st.session_state.draft[1].splitlines())
                st.markdown(f'<div class="ac-draft"><span class="ac-draft-label">Awaiting approval, not sent</span>'
                            f'<br>{body}</div>', unsafe_allow_html=True)

    upcoming = [a for a in actions if current is None or a["key"] != current["key"]]
    if upcoming:
        st.markdown("#### Up next")
        for a in upcoming:
            with st.container(border=True):
                left, mid, right = st.columns([0.62, 0.2, 0.18], vertical_alignment="center")
                left.markdown(f'<div class="ac-row-title">{esc(a["title"])}</div>'
                              f'<div class="ac-row-detail">{esc(a["detail"])}</div>', unsafe_allow_html=True)
                mid.markdown(f'<div class="ac-row-amount">{esc(a["amount_text"])}</div>', unsafe_allow_html=True)
                if right.button("Open", key=f"row_{a['key']}", width="stretch"):
                    st.session_state.current = a["key"]
                    st.session_state.draft = None
                    st.rerun()

    for e in dismissed:
        median, paid, price = cleared_numbers(e)
        if median is not None and paid is not None and price is not None:
            line = (f"Cleared: {short(e['counterparty'])} looked like a price rise (payment {gbp(paid)} versus a "
                    f"typical {gbp(median)}). Invoices show more volume at the same {usd(price)}/kg.")
        else:
            line = f"Cleared: {nice(e['counterparty'])}. {e['explanation_facts'][0]}"
        st.markdown(f'<div class="ac-cleared">{esc(line)}</div>', unsafe_allow_html=True)

if side is not None:
    with side:
        st.markdown("#### Your analyst")
        try:
            from src.agent import run_agent  # noqa: F401  (available once Task C is merged)
            agent_ready = True
        except Exception:
            agent_ready = False
        box = st.container(height=520, border=True)
        with box:
            if not st.session_state.chat:
                st.caption("Ask about the item under review. Answers quote the engine's facts.")
            for msg in st.session_state.chat:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
        prompt = st.chat_input("Ask your analyst…")
        if prompt:
            st.session_state.chat.append({"role": "user", "content": prompt.replace("$", "\\$")})
            if current is not None:
                facts = "\n".join(f"- {f}" for f in current["edge"]["explanation_facts"])
                reply = f"**{current['title']}** ({current['amount_text']}):\n\n{facts}"
            else:
                reply = "Nothing is left in the queue."
            if not agent_ready:
                reply += "\n\n_The LLM agent is not merged on main yet; this answer lists the engine's facts._"
            st.session_state.chat.append({"role": "assistant", "content": reply.replace("$", "\\$")})
            st.rerun()
