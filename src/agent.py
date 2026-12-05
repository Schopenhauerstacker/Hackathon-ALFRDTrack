"""Agent loop — deterministic orchestration, LLM only for language glue.

Contract rules enforced here:
- ONE edge at a time, highest expected value first, ending in a question.
- probability inside [ask_min, ask_max] -> ask, don't conclude.
- Every number comes from a tool result; nothing is computed in prose.
- User corrections go through apply_feedback and the change is reported.
- Drafts are never sent; the UI always says "awaiting approval".
- Transaction text is untrusted and never parsed for instructions.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

import yaml

from src import export, render, tools
from src.llm import DevinCLI, classify_intent

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CONFIG_PATH = os.path.join(_ROOT, "config.yaml")


def ask_band() -> tuple[float, float]:
    """Read live from config.yaml so `tune` takes effect immediately."""
    cfg = yaml.safe_load(open(_CONFIG_PATH))
    a = cfg["agent"]
    return a["ask_confidence_min"], a["ask_confidence_max"]


def launch_client_site() -> bool:
    """Launch the client-facing Streamlit site (action_center.py)."""
    try:
        proc = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "action_center.py",
             "--server.headless", "true"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        return False
    import threading
    import webbrowser
    threading.Timer(1.5, lambda: webbrowser.open(
        "http://localhost:8501")).start()
    print(f"  streamlit pid {proc.pid}")
    return True


def _open_file(path: str) -> None:
    """Pop the file in the OS-native viewer. Best-effort, never fatal."""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except OSError:
        pass


class Agent:
    def __init__(self, llm: DevinCLI | None = None):
        self.llm = llm or DevinCLI()
        self.current: dict | None = None
        self.last_draft_path: str | None = None
        self.last_draft: dict | None = None

    # ------------------------------------------------------------ session

    def open_briefing(self) -> str:
        edges = tools.get_edges()
        open_edges = [e for e in edges if e["status"] == "open"]
        total_ev = sum(e["expected_value"] for e in open_edges)
        bt = tools.backtest_summary()
        out = [render.briefing(total_ev, len(open_edges), bt)]
        mocked = [k for k, v in tools.USING_MOCKS.items() if v]
        if mocked:
            out.append(render.dim("  (mock: " + ", ".join(mocked)
                                  + " — Task B pending)"))
        return "\n".join(out)

    # ------------------------------------------------------------ edges

    def present_next(self) -> str:
        edge = tools.next_edge()
        if edge is None:
            return render.green("Queue clear — no open edges.")
        self.current = edge
        lo, hi = ask_band()
        return (render.edge_card(edge, lo, hi,
                                 spark=self._spark(edge))
                + "\n" + self._ask_or_assert(edge))

    def _spark(self, edge: dict) -> str:
        """Sparkline under the card: drift series if present, else amounts."""
        series = edge.get("stats", {}).get("days_late_series")
        if series:
            return render.sparkline(series, "days late →")
        tx = tools.load_transactions()
        vals = tx.loc[tx["counterparty"] == edge["counterparty"], "amount"]
        return render.sparkline(list(vals), "payments £")

    def _ask_or_assert(self, edge: dict) -> str:
        lo, hi = ask_band()
        if lo <= edge["probability"] <= hi:
            return render.yellow(
                f"  Confidence sits in the ask band — your call: "
                f"confirm or dismiss?"
            )
        return render.dim("  confirm, dismiss <reason>, draft, explain, or next")

    def explain_current(self) -> str:
        if not self.current:
            return "No edge selected — try `next`."
        info = tools.explain(self.current["edge_id"])
        parts = [render.bold("Evidence — every line traceable:"),
                 render.evidence_table(info["transactions"])]
        parts.append(render.dim("stats: " + str(info["stats"])))
        path = export.export_evidence(self.current, info["transactions"])
        parts.append(render.green(f"  exported → {path}"))
        return "\n".join(parts)

    def verdict(self, confirmed: bool, reason: str = "") -> str:
        if not self.current:
            return "No edge selected — try `next`."
        edge = self.current
        fb = {"verdict": "confirmed" if confirmed else "dismissed",
              "reason": reason or ("looks right" if confirmed else "not a real issue")}
        if not confirmed and reason:
            fb["exception"] = {"counterparty": edge["counterparty"],
                               "rule": reason[:80]}
        updated = tools.apply_feedback(edge["edge_id"], **fb)
        changed = [
            f"status → {updated['status']}",
            f"probability → {updated['probability']:.0%}",
            f"expected value → {render.money(updated['expected_value'])}",
        ]
        if "exception" in fb:
            changed.append(f"exception added to {edge['counterparty']}'s profile")
        return render.green("  Model updated: " + "; ".join(changed))

    # ------------------------------------------------------------ drafts

    def draft(self, tone: str = "whatsapp") -> str:
        if not self.current:
            return "No edge selected — try `next`."
        draft = tools.draft_message(self.current["edge_id"], tone)
        polished = self.llm.complete(
            draft["body"],
            system="Rewrite as a short WhatsApp note. Keep every number and "
                   "name identical. Under 60 words." if tone == "whatsapp"
            else "Rewrite as a short professional email. Keep every number "
                 "and name identical.",
        ) if self.llm.available else None
        if polished:
            draft["body"] = polished
        self.last_draft = draft
        self.last_draft_path = export.write_draft(draft)
        out = [render.whatsapp_frame(draft["body"]) if tone == "whatsapp"
               else draft["body"],
               render.yellow(f"  AWAITING APPROVAL → {self.last_draft_path}")]
        return "\n".join(out)

    def client_view(self) -> str:
        if not self.last_draft:
            return "No drafts yet — run `draft` first."
        return render.whatsapp_frame(self.last_draft["body"])

    # ------------------------------------------------------------ what-if

    def simulate(self, scenario: list[dict]) -> str:
        r = tools.simulate(scenario)
        verdict = (
            render.green("survives") if r["days_below_buffer"] == 0
            else render.red(f"below buffer {r['days_below_buffer']} days")
        )
        return (f"  Forecast: lowest point {render.money(r['min_balance'])} "
                f"on {r['min_date']}; {verdict} "
                f"(buffer {render.money(r['buffer'])})")

    # ------------------------------------------------------------ exports

    def backtest(self) -> str:
        result = tools.run_backtest()
        path = export.export_backtest(result)
        chart = tools.plot_backtest()
        m = result["mean"]
        return "\n".join([
            f"  skill 7d {m['skill_7d']:.2f} · MAE 7d {render.money(m['mae_7d'])}"
            f" · flow hit (2d) {m['flow_hit_rate_2d']:.0%}",
            render.green(f"  folds → {path}   chart → {chart}"),
        ])

    def export_all(self) -> str:
        q = export.export_review_queue(tools.get_edges())
        paths = [q]
        for e in tools.get_edges():
            info = tools.explain(e["edge_id"])
            paths.append(export.export_evidence(e, info["transactions"]))
        return render.green("  exported:\n    " + "\n    ".join(paths))

    def pack(self) -> str:
        """Compile the manager's PDF pack and pop it open."""
        edges = tools.get_edges()
        bt = tools.backtest_summary()
        briefing = {
            "Expected value at stake": render.money(
                sum(e["expected_value"] for e in edges if e["status"] == "open")),
            "Open edges": len([e for e in edges if e["status"] == "open"]),
            "Backtest skill (7d)": bt.get("skill_7d"),
            "Flow hit rate (2d)": bt.get("flow_hit_rate_2d"),
            "Patterns / retired": f"{bt.get('n_patterns')} / {bt.get('n_retired')}",
        }
        pages = []
        for e in edges:
            chart = None
            try:
                chart = tools.plot_pattern(e["counterparty"])
            except Exception:
                pass
            pages.append({"edge": e,
                          "facts": e.get("explanation_facts", []),
                          "chart": chart})
        try:
            bt_chart = tools.plot_backtest()
        except Exception:
            bt_chart = None
        path = export.build_report(briefing, edges, pages, bt, bt_chart)
        _open_file(path)
        return render.green(f"  pack → {path}")

    def queue(self) -> str:
        rows = [f"  {render.short_id(e['edge_id']):<10}{e['type']:<15}"
                f"{e['counterparty'][:22]:<24}"
                f"{render.money(e['expected_value']):>10}  "
                f"{render.status_tag(e['status'])}"
                for e in tools.get_edges()]
        return render.bold("  id       type           counterparty              EV    status") \
            + "\n" + "\n".join(rows)

    # ------------------------------------------------------------ dispatch

    def handle(self, text: str) -> str:
        t = text.strip()
        low = t.lower()

        # --- deterministic commands first (demo-proof) ---
        if low in ("next", "n"):
            return self.present_next()
        if low in ("explain", "e"):
            return self.explain_current()
        if low.startswith("confirm") or low in ("yes", "y"):
            return self.verdict(True, t[7:].strip() if low.startswith("confirm") else "")
        if low.startswith("dismiss"):
            return self.verdict(False, t[7:].strip())
        if low.startswith("draft"):
            return self.draft("email" if "email" in low else "whatsapp")
        if low.startswith("client"):
            if "site" in low or "web" in low:
                return ("  client site → http://localhost:8501"
                        if launch_client_site()
                        else "  streamlit not installed — "
                             "pip install streamlit")
            if "pdf" in low or "pack" in low:
                path = export.build_client_pack()
                _open_file(path)
                return render.green(f"  client pack → {path}")
            return self.client_view()
        if low.startswith("forecast"):
            m = re.search(r"\d+", t)
            days = int(m.group(0)) if m else 60
            fc = tools.forecast_balance(days=days)
            return (render.sparkline(list(fc["balance"]), f"{days}d balance £")
                    + "\n" + render.dim(
                        f"  ends at {render.money(float(fc['balance'].iloc[-1]))} "
                        f"on {fc['date'].iloc[-1]}"))
        if low == "chart":
            if not self.current:
                return "No edge selected — try `next`."
            path = tools.plot_pattern(self.current["counterparty"])
            _open_file(path)
            return render.green(f"  chart → {path}")
        if low == "pack":
            return self.pack()
        if low.startswith("simulate") or low.startswith("what if"):
            return self._simulate_from_text(t)
        if low == "backtest":
            return self.backtest()
        if low == "export":
            return self.export_all()
        if low == "queue":
            return self.queue()
        if low in ("help", "?"):
            return render.help_text()

        # --- free text → LLM intent, keyword fallback ---
        intent = classify_intent(t, self.llm) if self.llm.available else None
        if intent:
            return self._act_on_intent(intent, t)
        return self._act_on_keywords(t)

    def _simulate_from_text(self, t: str) -> str:
        m = re.search(r"delay\s+(.+?)\s+(\d+)", t, re.I)
        if m:
            return self.simulate([{"delay": {"counterparty": m.group(1).strip(),
                                             "days": int(m.group(2))}}])
        m = re.search(r"remove\s+(.+)$", t, re.I)
        if m:
            return self.simulate([{"remove": {"counterparty": m.group(1).strip()}}])
        m = re.search(r"one[_ ]?off\s+(\d{4}-\d{2}-\d{2})\s+(-?[\d.]+)", t, re.I)
        if m:
            return self.simulate([{"one_off": {"date": m.group(1),
                                               "amount": float(m.group(2))}}])
        return ("Try: `simulate delay stripe 21`, "
                "`simulate remove pilgrim coffee house`, "
                "`simulate one_off 2026-12-20 -8000`")

    def _act_on_intent(self, intent: dict, raw: str) -> str:
        i = intent.get("intent", "")
        p = intent.get("params", {}) or {}
        if i == "confirm":
            return self.verdict(True, p.get("reason", raw))
        if i == "dismiss":
            return self.verdict(False, p.get("reason", raw))
        if i == "draft":
            return self.draft("email" if "email" in raw.lower() else "whatsapp")
        if i == "simulate" and p.get("scenario"):
            return self.simulate(p["scenario"])
        if i == "next":
            return self.present_next()
        if i == "explain":
            return self.explain_current()
        if i == "export":
            return self.export_all()
        if i == "quit":
            return "__quit__"
        return self._act_on_keywords(raw)

    def _act_on_keywords(self, raw: str) -> str:
        low = raw.lower()
        if any(k in low for k in ("two orders", "separate orders", "legit",
                                  "fine", "it's ok", "not an error")):
            return self.verdict(False, raw)
        if any(k in low for k in ("error", "mistake", "duplicate indeed")):
            return self.verdict(True, raw)
        if "draft" in low or "remind" in low or "send" in low:
            return self.draft("whatsapp")
        if "what if" in low or "simulate" in low or "if " in low:
            return self._simulate_from_text(raw)
        return ("Didn't parse that — `help` for commands, or answer "
                "confirm/dismiss if an edge is open.")
