"""Decision-tree navigator — the live-demo interface.

A stack of menu nodes. Numbers descend, `b`/`back` pops, `q` quits.
Anything that isn't a menu key falls through to Agent.handle, so free
text (and the devin -p intent path) works at every level.

Each menu is rebuilt on entry, so data shown is always current.
"""
from __future__ import annotations

import yaml

from src import export, render, tools
from src.agent import Agent


def _cfg() -> dict:
    return yaml.safe_load(open("config.yaml"))


class Navigator:
    def __init__(self, agent: Agent):
        self.agent = agent
        self.stack: list[dict] = []

    # ------------------------------------------------------------- run

    def run(self) -> None:
        self._push(self._root())
        print(self.agent.open_briefing())
        while self.stack:
            node = self.stack[-1]
            print(node["render"]())
            try:
                text = input(render.cyan(f"\n{node['crumb']} ▸ ")).strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not text:
                continue
            low = text.lower()
            if low in ("q", "quit", "exit"):
                break
            if low in ("b", "back"):
                self.stack.pop()
                continue
            choice = self._match(node, low)
            if choice is None:
                # not a menu key -> hand to the agent (LLM / keywords)
                out = self.agent.handle(text)
                if out == "__quit__":
                    break
                print(out)
                continue
            result = choice["fn"]()
            self._apply(result)

    def _match(self, node: dict, low: str) -> dict | None:
        for i, opt in enumerate(node["_opts"], 1):
            if low == str(i) or low == opt.get("key", ""):
                return opt
        return None

    def _apply(self, result) -> None:
        if isinstance(result, dict):          # submenu -> descend
            self._push(result)
        elif isinstance(result, str) and result:   # text -> print
            print(result)

    def _push(self, node: dict) -> None:
        node.setdefault("crumb", "stand-in")
        if self.stack:
            node["crumb"] = self.stack[-1]["crumb"] + "/" + node["key"]
        self.stack.append(node)

    @staticmethod
    def _menu(key: str, title: str, options, header="") -> dict:
        """options: list of (label, fn) or a callable returning one — callables
        re-evaluate on every render so lists stay fresh."""
        node: dict = {"key": key, "_opts": []}

        def _render() -> str:
            src = options() if callable(options) else options
            node["_opts"] = [
                {"key": str(i), "label": label, "fn": fn}
                for i, (label, fn) in enumerate(src, 1)]
            out = [render.LINE, f"  {render.bold(title)}", render.LINE]
            h = header() if callable(header) else header
            if h:
                out.append(h)
            for i, o in enumerate(node["_opts"], 1):
                out.append(f"  {render.bold(str(i))}  {o['label']}")
            out.append(render.dim("  b back · q quit · or type anything"))
            return "\n".join(out)

        node["render"] = _render
        node["_opts"] = [{"key": str(i), "label": l, "fn": f}
                         for i, (l, f) in enumerate(
                             options() if callable(options) else options, 1)]
        return node

    # ------------------------------------------------------------- root

    def _root(self) -> dict:
        def header():
            edges = [e for e in tools.get_edges() if e["status"] == "open"]
            ev = sum(e["expected_value"] for e in edges)
            return (f"  {render.money(ev)} at stake · "
                    f"{len(edges)} open edges")

        return self._menu("stand-in", "STAND-IN — where to?", [
            ("edges     — review queue, inspect, decide, draft",
             lambda: self._edges_menu()),
            ("data      — transactions, counterparties, balances",
             lambda: self._data_menu()),
            ("models    — detectors, thresholds, live tuning",
             lambda: self._models_menu()),
            ("forecast  — forecast, simulate, backtest",
             lambda: self._forecast_menu()),
            ("generate  — drafts, CSVs, charts, PDF pack",
             lambda: self._generate_menu()),
        ], header=header)

    # ------------------------------------------------------------- edges

    def _edges_menu(self) -> dict:
        def options():
            return [
                (f"{e['edge_id']}  {e['type']:<15}{e['counterparty']:<24}"
                 f"EV {render.money(e['expected_value']):>10}  {e['status']}",
                 (lambda eid: (lambda: self._edge_menu(eid)))(e["edge_id"]))
                for e in tools.get_edges()
            ]
        return self._menu("edges", "Edges — pick one", options)

    def _edge_menu(self, edge_id: str) -> dict:
        def header():
            edge = next(e for e in tools.get_edges()
                        if e["edge_id"] == edge_id)
            self.agent.current = edge
            from src.agent import ask_band
            lo, hi = ask_band()
            return render.edge_card(edge, lo, hi,
                                    spark=self.agent._spark(edge))
        return self._menu(edge_id, f"Edge {edge_id} — do what?", [
            ("explain   — source transactions, stats, evidence CSV",
             lambda: self.agent.explain_current()),
            ("chart     — pattern PNG, opens in viewer",
             lambda: self._do_chart()),
            ("decide    — confirm or dismiss with a reason",
             lambda: self._decide_menu(edge_id)),
            ("draft     — client message, never sent",
             lambda: self._draft_menu(edge_id)),
            ("simulate  — what-if on this counterparty",
             lambda: self._simulate_menu(
                 next(e for e in tools.get_edges()
                      if e["edge_id"] == edge_id)["counterparty"])),
        ], header=header)

    def _decide_menu(self, edge_id: str) -> dict:
        def confirm():
            reason = input(render.cyan("  reason (optional): ")).strip()
            self.agent.current = next(
                e for e in tools.get_edges() if e["edge_id"] == edge_id)
            return self.agent.verdict(True, reason)

        def dismiss():
            reason = input(render.cyan("  why is it not an issue? ")).strip()
            self.agent.current = next(
                e for e in tools.get_edges() if e["edge_id"] == edge_id)
            return self.agent.verdict(False, reason)

        return self._menu("decide", "Verdict?", [
            ("confirm  — it's real", confirm),
            ("dismiss  — not an issue, add exception to profile", dismiss),
        ])

    def _draft_menu(self, edge_id: str) -> dict:
        def go(tone):
            self.agent.current = next(
                e for e in tools.get_edges() if e["edge_id"] == edge_id)
            return self.agent.draft(tone)
        return self._menu("draft", "Draft channel?", [
            ("whatsapp  — phone-frame preview + .md file", lambda: go("whatsapp")),
            ("email     — .eml file + body preview", lambda: go("email")),
        ])

    def _simulate_menu(self, counterparty: str) -> dict:
        def delay():
            days = input(render.cyan("  delay how many days? ")).strip()
            return self.agent.simulate(
                [{"delay": {"counterparty": counterparty,
                            "days": int(days or 0)}}])

        def remove():
            return self.agent.simulate(
                [{"remove": {"counterparty": counterparty}}])

        def one_off():
            raw = input(render.cyan("  YYYY-MM-DD amount: ")).strip().split()
            return self.agent.simulate(
                [{"one_off": {"date": raw[0], "amount": float(raw[1])}}])

        return self._menu("simulate", f"What-if on {counterparty}?", [
            ("delay     — push their payments N days", delay),
            ("remove    — they stop paying entirely", remove),
            ("one-off   — add a single transaction", one_off),
        ])

    def _do_chart(self):
        if not self.agent.current:
            return "No edge selected."
        from src.agent import _open_file
        path = tools.plot_pattern(self.agent.current["counterparty"])
        _open_file(path)
        return render.green(f"  chart → {path}")

    # ------------------------------------------------------------- data

    def _data_menu(self) -> dict:
        tx = tools.load_transactions()
        cps = sorted(tx["counterparty"].unique())
        options = [
            ("transactions — the full table", lambda: self._tx_table()),
            ("balances     — balance sparkline", lambda: self._balances()),
        ]
        for cp in cps:
            options.append((f"{cp:<26} — stats, sparkline, chart",
                            lambda cp=cp: self._counterparty_menu(cp)))
        header = (f"  {len(tx)} transactions · "
                  f"{tx['date'].min().date()} → {tx['date'].max().date()} · "
                  f"{len(cps)} counterparties")
        return self._menu("data", "Data — look at what?", options,
                          header=header)

    def _tx_table(self) -> str:
        tx = tools.load_transactions()
        return render.evidence_table(tx.tail(20)) + \
            render.dim(f"\n  …{max(0, len(tx) - 20)} earlier rows elided")

    def _balances(self) -> str:
        tx = tools.load_transactions().sort_values("date")
        return render.sparkline(list(tx["balance"]), "balance £ over time")

    def _counterparty_menu(self, cp: str) -> dict:
        tx = tools.load_transactions()
        sub = tx[tx["counterparty"] == cp]
        inflow = sub.loc[sub["amount"] > 0, "amount"].sum()
        outflow = sub.loc[sub["amount"] < 0, "amount"].sum()
        header = "\n".join([
            f"  {cp}: {len(sub)} tx · in {render.money(inflow)} · "
            f"out {render.money(outflow)}",
            render.sparkline(list(sub["amount"]), "payments £"),
        ])
        return self._menu(f"cp:{cp[:12]}", f"{cp} — do what?", [
            ("table   — their transactions",
             lambda: render.evidence_table(sub)),
            ("chart   — pattern PNG, opens in viewer",
             lambda: self._cp_chart(cp)),
        ], header=header)

    def _cp_chart(self, cp: str):
        from src.agent import _open_file
        path = tools.plot_pattern(cp)
        _open_file(path)
        return render.green(f"  chart → {path}")

    # ------------------------------------------------------------- models

    def _models_menu(self) -> dict:
        cfg = _cfg()
        counts = {}
        for e in tools.get_edges():
            counts[e["type"]] = counts.get(e["type"], 0) + 1

        def det(name, cfg_section):
            n = counts.get(name, 0)
            body = "\n".join(f"      {k}: {v}" for k, v in cfg_section.items())
            return (f"{name:<15} — {n} edges found\n{render.dim(body)}",
                    lambda n=name, s=cfg_section: self._model_detail(n, s))

        d = cfg["detectors"]
        return self._menu("models", "Models & detectors", [
            det("duplicate", d["duplicate"]),
            det("price_increase", d["price_increase"]),
            det("client_drift", d["client_drift"]),
            det("pattern_break", cfg["pattern_monitor"]),
            ("tune a threshold — writes config.yaml, takes effect now",
             lambda: self._tune()),
            ("re-run detection — rebuild edge list",
             lambda: self._rerun()),
        ])

    def _model_detail(self, name: str, cfg_section: dict) -> str:
        edges = [e for e in tools.get_edges() if e["type"] == name]
        lines = [render.bold(f"{name} — thresholds (config.yaml)")]
        lines += [f"    {k}: {v}" for k, v in cfg_section.items()]
        if edges:
            lines.append("    → edges found: "
                         + ", ".join(e["edge_id"] for e in edges))
        else:
            lines.append("    → no current edges")
        return "\n".join(lines)

    def _tune(self) -> str:
        key = input(render.cyan("  threshold to change (e.g. ask_confidence_min): ")).strip()
        val = input(render.cyan("  new value: ")).strip()
        try:
            num = float(val)
            val = int(num) if num == int(num) else num
        except ValueError:
            return "Not a number — aborted."
        cfg = _cfg()
        found = self._deep_set(cfg, key, val)
        if not found:
            return f"No threshold named {key}."
        with open("config.yaml", "w") as f:
            yaml.safe_dump(cfg, f, sort_keys=False)
        return render.green(f"  {key} → {val} (config.yaml updated)")

    def _deep_set(self, d: dict, key: str, val) -> bool:
        for k, v in d.items():
            if k == key:
                d[k] = val
                return True
            if isinstance(v, dict) and self._deep_set(v, key, val):
                return True
        return False

    def _rerun(self) -> str:
        edges = tools.get_edges()
        return render.green(
            f"  detection re-ran: {len(edges)} edges, "
            f"{sum(e['expected_value'] for e in edges if e['status']=='open'):.2f} open EV")

    # ------------------------------------------------------------- forecast

    def _forecast_menu(self) -> dict:
        return self._menu("forecast", "Forecast & what-if", [
            ("forecast  — N-day balance path + sparkline",
             lambda: self._do_forecast()),
            ("simulate  — scenario what-if",
             lambda: self._simulate_menu(self.agent.current["counterparty"]
                 if self.agent.current else "Nunhead Steam")),
            ("backtest  — walk-forward skill numbers",
             lambda: self.agent.backtest()),
        ])

    def _do_forecast(self) -> str:
        days = input(render.cyan("  horizon days [60]: ")).strip() or "60"
        fc = tools.forecast_balance(days=int(days))
        return (render.sparkline(list(fc["balance"]), f"{days}d balance £")
                + "\n" + render.dim(
                    f"  ends at {render.money(float(fc['balance'].iloc[-1]))} "
                    f"on {fc['date'].iloc[-1]}"))

    # ------------------------------------------------------------- generate

    def _generate_menu(self) -> dict:
        return self._menu("generate", "Generate — what artifact?", [
            ("draft       — client message for current edge",
             lambda: self._draft_menu(
                 self.agent.current["edge_id"] if self.agent.current
                 else tools.get_edges()[0]["edge_id"])),
            ("csvs        — review queue + evidence packs",
             lambda: self.agent.export_all()),
            ("charts      — pattern PNG for every counterparty with an edge",
             lambda: self._all_charts()),
            ("pdf pack    — the manager's fileable report",
             lambda: self.agent.pack()),
        ])

    def _all_charts(self) -> str:
        paths = []
        for e in tools.get_edges():
            try:
                paths.append(tools.plot_pattern(e["counterparty"]))
            except Exception:
                pass
        return render.green("  charts:\n    " + "\n    ".join(paths))
