"""Artifact writer: drafts for the client channel, CSVs and charts for the
client manager. Everything lands under outputs/. Nothing is ever sent."""
from __future__ import annotations

import csv
import os

DRAFTS = os.path.join("outputs", "drafts")
CHARTS = os.path.join("outputs", "charts")
EXPORTS = os.path.join("outputs", "exports")

for d in (DRAFTS, CHARTS, EXPORTS):
    os.makedirs(d, exist_ok=True)


def _stamp() -> str:
    from datetime import datetime
    return datetime.now().strftime("%Y%m%d_%H%M")


def write_draft(draft: dict) -> str:
    """Write a draft to disk. Returns the path. Never sends."""
    eid = draft["edge_id"]
    if draft["channel"] == "email":
        path = os.path.join(DRAFTS, f"email_{eid}_{_stamp()}.eml")
        content = (
            f"To: maya@larkhallcoffee.test\n"
            f"From: fiona@keaneandkeith.test\n"
            f"Subject: {draft['subject']}\n"
            f"X-Draft-Status: awaiting-approval\n\n"
            f"{draft['body']}\n"
        )
    else:
        path = os.path.join(DRAFTS, f"whatsapp_{eid}_{_stamp()}.md")
        content = (
            f"<!-- DRAFT — awaiting Fiona's approval. Not sent. -->\n\n"
            f"**To:** Maya Fernandes (WhatsApp)\n\n"
            f"{draft['body']}\n"
        )
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def export_review_queue(edges: list[dict]) -> str:
    path = os.path.join(EXPORTS, "review_queue.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["edge_id", "type", "counterparty", "amount_at_stake",
                    "probability", "expected_value", "status"])
        for e in edges:
            w.writerow([e["edge_id"], e["type"], e["counterparty"],
                        f"{e['amount_at_stake']:.2f}", f"{e['probability']:.2f}",
                        f"{e['expected_value']:.2f}", e["status"]])
    return path


def export_evidence(edge: dict, transactions) -> str:
    path = os.path.join(EXPORTS, f"evidence_{edge['edge_id']}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["tx_id", "date", "counterparty", "amount", "description"])
        for _, r in transactions.iterrows():
            w.writerow([r["tx_id"], str(r["date"].date()), r["counterparty"],
                        f"{r['amount']:.2f}", r["description"]])
        w.writerow([])
        w.writerow(["# facts"])
        for fact in edge.get("explanation_facts", []):
            w.writerow([fact])
    return path


def export_backtest(result: dict) -> str:
    path = os.path.join(EXPORTS, "backtest_folds.csv")
    folds = result.get("folds", [])
    if not folds:
        return path
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(folds[0].keys()))
        w.writeheader()
        w.writerows(folds)
    return path


def copy_chart(src_path: str) -> str:
    """Plots already write into outputs/charts; return the path unchanged so
    callers have one function to hand to the UI."""
    return src_path
