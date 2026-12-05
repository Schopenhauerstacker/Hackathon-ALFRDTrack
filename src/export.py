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


def log_approval(item: str) -> str:
    """Record a human approval. Never sends anything."""
    from datetime import datetime
    path = os.path.join(EXPORTS, "approvals.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["item", "approved_at", "sent"])
        w.writerow([item, datetime.now().isoformat(timespec="seconds"), "no"])
    return path


def copy_chart(src_path: str) -> str:
    """Plots already write into outputs/charts; return the path unchanged so
    callers have one function to hand to the UI."""
    return src_path


def build_report(briefing: dict, edges: list[dict],
                 edge_pages: list[dict], backtest: dict,
                 backtest_chart: str | None = None) -> str:
    """Compile the manager's pack: outputs/report.pdf.

    edge_pages items: {"edge": edge, "facts": [str], "chart": png path|None}
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib import image as mpimg

    path = os.path.join("outputs", "report.pdf")
    with PdfPages(path) as pdf:
        # cover: briefing
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.1, 0.9, "Treasury review pack", fontsize=20, weight="bold")
        fig.text(0.1, 0.85, "Larkhall Coffee Roasters — Keane & Keith", fontsize=12)
        y = 0.78
        for k, v in briefing.items():
            fig.text(0.1, y, f"{k}: {v}", fontsize=11)
            y -= 0.035
        pdf.savefig(fig); plt.close(fig)

        # queue table
        fig, ax = plt.subplots(figsize=(8.27, 11.69))
        ax.axis("off")
        ax.set_title("Review queue — ranked by expected value", fontsize=14)
        rows = [[e["edge_id"], e["type"], e["counterparty"],
                 f"{e['amount_at_stake']:.2f}", f"{e['probability']:.0%}",
                 f"{e['expected_value']:.2f}", e["status"]] for e in edges]
        ax.table(cellText=rows,
                 colLabels=["id", "type", "counterparty", "at stake",
                            "p", "EV", "status"],
                 loc="center", cellLoc="left")
        pdf.savefig(fig); plt.close(fig)

        # one page per edge: facts + pattern chart
        for page in edge_pages:
            e = page["edge"]
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.1, 0.93, f"{e['edge_id']} — {e['type']} — {e['counterparty']}",
                     fontsize=14, weight="bold")
            fig.text(0.1, 0.90, f"at stake £{e['amount_at_stake']:.2f} · "
                     f"p {e['probability']:.0%} · EV £{e['expected_value']:.2f} · "
                     f"{e['status']}", fontsize=10)
            y = 0.85
            for fact in page["facts"]:
                fig.text(0.1, y, "• " + fact, fontsize=9, wrap=True)
                y -= 0.04
            if page.get("chart") and os.path.exists(page["chart"]):
                ax = fig.add_axes([0.1, 0.08, 0.8, 0.45])
                ax.imshow(mpimg.imread(page["chart"]))
                ax.axis("off")
            pdf.savefig(fig); plt.close(fig)

        # backtest page
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.1, 0.93, "Backtest", fontsize=14, weight="bold")
        y = 0.88
        for k, v in backtest.items():
            fig.text(0.1, y, f"{k}: {v}", fontsize=10)
            y -= 0.03
        if backtest_chart and os.path.exists(backtest_chart):
            ax = fig.add_axes([0.1, 0.1, 0.8, 0.5])
            ax.imshow(mpimg.imread(backtest_chart))
            ax.axis("off")
        pdf.savefig(fig); plt.close(fig)
    return path


def build_client_pack() -> str:
    """Compile pending client drafts into outputs/client_drafts.pdf —
    the pages Fiona reviews before anything reaches Maya."""
    import glob
    import textwrap
    from datetime import datetime

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    drafts = sorted(glob.glob(os.path.join(DRAFTS, "*")),
                    key=os.path.getmtime)
    path = os.path.join("outputs", "client_drafts.pdf")
    with PdfPages(path) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.1, 0.9, "Client drafts — awaiting approval",
                 fontsize=20, weight="bold")
        fig.text(0.1, 0.86, f"Maya — Larkhall Coffee Roasters · "
                 f"{len(drafts)} drafts · nothing is sent",
                 fontsize=12)
        fig.text(0.1, 0.82, datetime.now().strftime("%d %b %Y %H:%M"),
                 fontsize=10)
        pdf.savefig(fig); plt.close(fig)

        for i, draft in enumerate(drafts, 1):
            body = open(draft, encoding="utf-8").read()
            if draft.endswith(".md"):
                body = "\n".join(
                    l for l in body.splitlines()
                    if not l.startswith(("<!--", "**To:**"))).strip()
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.1, 0.94, f"Draft {i} — {os.path.basename(draft)}",
                     fontsize=13, weight="bold")
            fig.text(0.1, 0.91, "status: AWAITING APPROVAL",
                     fontsize=9, color="#b45309")
            wrapped = "\n".join(
                textwrap.fill(l, 95) if l.strip() else ""
                for l in body.splitlines())
            fig.text(0.1, 0.86, wrapped, fontsize=9, family="monospace",
                     va="top")
            pdf.savefig(fig); plt.close(fig)
    return path
