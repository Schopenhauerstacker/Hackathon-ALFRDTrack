"""Decision-tree navigator — the live-demo interface.

A stack of menu nodes. With questionary installed, arrow keys drive it
(pointer ❯, Enter to descend, Esc/Back choice to pop). Without it, the
numbered fallback reads keystrokes the same way. Anything that isn't a
menu key falls through to Agent.handle, so free text (and the devin -p
intent path) works at every level.
"""
from __future__ import annotations

import os

import yaml

from src import export, render, tools
from src.agent import Agent, _open_file

try:
    import questionary
    from questionary import Choice, Separator
    HAVE_Q = True
except ImportError:
    HAVE_Q = False

# escape hatch: MIDEX_NO_ARROWS=1 forces the numbered-key mode
if os.environ.get("MIDEX_NO_ARROWS") == "1":
    HAVE_Q = False

_BACK, _QUIT, _TYPED, _POP = "__back__", "__quit__", "__typed__", "__pop__"


def _prompt(msg: str, default: str = "") -> str:
    if HAVE_Q:
        return (questionary.text(msg, default=default).ask() or "").strip()
    return input(msg).strip()


def _confirm(msg: str) -> bool:
    if HAVE_Q:
        return bool(questionary.confirm(msg, default=True).ask())
    return input(msg + " [Y/n] ").strip().lower() not in ("n", "no")


def _progress(steps: list[tuple[str, object]]) -> list:
    """Run (label, fn) steps under a generation bar. Returns results."""
    results = []
    try:
        from tqdm import tqdm
        with tqdm(total=len(steps), ncols=74,
                  bar_format="  {desc:<38}{bar} {percentage:3.0f}%") as bar:
            for label, fn in steps:
                bar.set_description_str(f"  {label}")
                results.append(fn())
                bar.update(1)
    except ImportError:
        for label, fn in steps:
            print(f"  … {label}")
            results.append(fn())
    return results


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
            node["refresh"]()
            if HAVE_Q:
                if not self._turn_arrows(node):
                    break
            else:
                if not self._turn_keys(node):
                    break

    def _turn_arrows(self, node: dict) -> bool:
        print(render.LINE)
        print(f"  {render.bold(node['title'])}")
        hdr = node["header_text"]()
        if hdr:
            print(hdr)
        choices = [Choice(title=o["label"], value=o) for o in node["_opts"]]
        choices += [Separator(),
                    Choice("⌨  type a message instead", _TYPED)]
        if len(self.stack) > 1:
            choices.append(Choice("↩  back", _BACK))
        choices.append(Choice("✖  quit", _QUIT))
        sel = questionary.select(
            node["crumb"], choices=choices, qmark="▸", pointer="❯",
            instruction="(↑↓ move, Enter select)").ask()
        if sel is None or sel == _QUIT:
            return False
        if sel == _BACK:
            self.stack.pop()
            return True
        if sel == _TYPED:
            return self._typed(node)
        self._apply(sel["fn"]())
        return True

    def _turn_keys(self, node: dict) -> bool:
        print(node["render"]())
        try:
            text = input(render.cyan(f"\n{node['crumb']} ▸ ")).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if not text:
            return True
        low = text.lower()
        if low in ("q", "quit", "exit"):
            return False
        if low in ("b", "back"):
            self.stack.pop()
            return True
        choice = self._match(node, low)
        if choice is not None:
            self._apply(choice["fn"]())
            return True
        out = self.agent.handle(text)
        if out == "__quit__":
            return False
        print(out)
        return True

    def _typed(self, node: dict) -> bool:
        text = _prompt(f"{node['crumb']} ▸ ")
        low = text.lower()
        if not text:
            return True
        if low in ("q", "quit", "exit"):
            return False
        if low in ("b", "back"):
            self.stack.pop()
            return True
        out = self.agent.handle(text)
        if out == "__quit__":
            return False
        print(out)
        return True

    def _match(self, node: dict, low: str) -> dict | None:
        for i, opt in enumerate(node["_opts"], 1):
            if low == str(i) or low == opt.get("key", ""):
                return opt
        return None

    def _apply(self, result) -> None:
        if result == _POP:
            self.stack.pop()
        elif isinstance(result, dict):        # submenu -> descend
            self._push(result)
        elif isinstance(result, str) and result:   # text -> print
            print(result)

    def _push(self, node: dict) -> None:
        node.setdefault("crumb", "midex")
        if self.stack:
            node["crumb"] = self.stack[-1]["crumb"] + "/" + node["key"]
        self.stack.append(node)

    @staticmethod
    def _menu(key: str, title: str, options, header="") -> dict:
        """options: list of (label, fn) or a callable returning one — callables
        re-evaluate on every refresh so lists stay fresh."""
        node: dict = {"key": key, "title": title, "_opts": []}

        def refresh():
            src = options() if callable(options) else options
            node["_opts"] = [
                {"key": str(i), "label": label, "fn": fn}
                for i, (label, fn) in enumerate(src, 1)]

        def header_text() -> str:
            return header() if callable(header) else header

        def _render() -> str:
            refresh()
            out = [render.LINE, f"  {render.bold(title)}", render.LINE]
            h = header_text()
            if h:
                out.append(h)
            for i, o in enumerate(node["_opts"], 1):
                out.append(f"  {render.bold(str(i))}  {o['label']}")
            out.append(render.dim("  b back · q quit · or type anything"))
            return "\n".join(out)

        node.update(refresh=refresh, header_text=header_text, render=_render)
        refresh()
        return node

    # ------------------------------------------------------------- root

    def _root(self) -> dict:
        def header():
            edges = [e for e in tools.get_edges() if e["status"] == "open"]
            ev = sum(e["expected_value"] for e in edges)
            return (f"  {render.money(ev)} at stake · "
                    f"{len(edges)} open edges")

        return self._menu("midex", "MIDEX — where to?", [
            ("edges     — review queue, inspect, decide, draft",
             lambda: self._edges_menu()),
            ("data      — transactions, counterparties, balances",
             lambda: self._data_menu()),
            ("models    — detectors, thresholds, live tuning",
             lambda: self._models_menu()),
            ("forecast  — forecast, simulate, backtest",
             lambda: self._forecast_menu()),
            ("generate  — drafts, CSVs, charts, PDF pack, downloads",
             lambda: self._generate_menu()),
        ], header=header)

    # ------------------------------------------------------------- edges

    def _edges_menu(self) -> dict:
        def options():
            return [
                (f"{render.short_id(e['edge_id'])}  "
                 f"{e['type']:<15}{e['counterparty'][:22]:<24}"
                 f"EV {render.money(e['expected_value']):>10}  "
                 f"{render.status_tag(e['status'])}",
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
        return self._menu(render.short_id(edge_id),
                          f"Edge {render.short_id(edge_id)} — do what?", [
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
            reason = _prompt("  reason (optional): ")
            self.agent.current = next(
                e for e in tools.get_edges() if e["edge_id"] == edge_id)
            print(self.agent.verdict(True, reason))
            return _POP

        def dismiss():
            reason = _prompt("  why is it not an issue? ")
            self.agent.current = next(
                e for e in tools.get_edges() if e["edge_id"] == edge_id)
            print(self.agent.verdict(False, reason))
            return _POP

        return self._menu("decide", "Verdict?", [
            ("confirm  — it's real", confirm),
            ("dismiss  — not an issue, add exception to profile", dismiss),
        ])

    def _draft_menu(self, edge_id: str) -> dict:
        def go(tone):
            self.agent.current = next(
                e for e in tools.get_edges() if e["edge_id"] == edge_id)
            print(_progress([(f"drafting {tone}", 
                              lambda: None),
                             ("writing file",
                              lambda: self.agent.draft(tone))])[1])
            if _confirm("open drafts folder?"):
                _open_file(os.path.abspath(export.DRAFTS))
            return _POP
        return self._menu("draft", "Draft channel?", [
            ("whatsapp  — phone-frame preview + .md file", lambda: go("whatsapp")),
            ("email     — .eml file + body preview", lambda: go("email")),
        ])

    def _simulate_menu(self, counterparty: str) -> dict:
        def delay():
            days = _prompt("  delay how many days? ", "21")
            return self.agent.simulate(
                [{"delay": {"counterparty": counterparty,
                            "days": int(days or 0)}}])

        def remove():
            return self.agent.simulate(
                [{"remove": {"counterparty": counterparty}}])

        def one_off():
            raw = _prompt("  YYYY-MM-DD amount: ").split()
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
        opts = [det(name, section) for name, section in d.items()
                if isinstance(section, dict)]
        opts.append(det("pattern_break", cfg["pattern_monitor"]))
        opts += [
            ("tune a threshold — writes config.yaml, takes effect now",
             lambda: self._tune()),
            ("re-run detection — rebuild edge list",
             lambda: self._rerun()),
        ]
        return self._menu("models", "Models & detectors", opts)

    def _model_detail(self, name: str, cfg_section: dict) -> str:
        edges = [e for e in tools.get_edges() if e["type"] == name]
        lines = [render.bold(f"{name} — thresholds (config.yaml)")]
        lines += [f"    {k}: {v}" for k, v in cfg_section.items()]
        if edges:
            lines.append("    → edges found: "
                         + ", ".join(render.short_id(e["edge_id"])
                                    for e in edges))
        else:
            lines.append("    → no current edges")
        return "\n".join(lines)

    def _tune(self) -> str:
        key = _prompt("  threshold to change (e.g. ask_confidence_min): ")
        val = _prompt("  new value: ")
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
        edges = tools.refresh_edges()
        return render.green(
            f"  detection re-ran: {len(edges)} edges, "
            f"{sum(e['expected_value'] for e in edges if e['status']=='open'):.2f} open EV")

    # ------------------------------------------------------------- forecast

    def _forecast_menu(self) -> dict:
        hdr = (render.dim("  ⚠ forecast layer is mocked — Task B pending")
               if tools.USING_MOCKS.get("forecast") else "")
        return self._menu("forecast", "Forecast & what-if", [

            ("forecast  — N-day balance path + sparkline",
             lambda: self._do_forecast()),
            ("simulate  — scenario what-if",
             lambda: self._simulate_menu(self.agent.current["counterparty"]
                 if self.agent.current else "stripe")),
            ("backtest  — walk-forward skill numbers",
             lambda: self.agent.backtest()),
        ], header=hdr)

    def _do_forecast(self) -> str:
        days = _prompt("  horizon days [60]: ", "60") or "60"
        fc = tools.forecast_balance(days=int(days))
        return (render.sparkline(list(fc["balance"]), f"{days}d balance £")
                + "\n" + render.dim(
                    f"  ends at {render.money(float(fc['balance'].iloc[-1]))} "
                    f"on {fc['date'].iloc[-1]}"))

    # ------------------------------------------------------------- generate

    def _generate_menu(self) -> dict:
        return self._menu("generate", "Generate & download", [
            ("draft for current edge — .md / .eml + preview",
             lambda: self._draft_menu(
                 self.agent.current["edge_id"] if self.agent.current
                 else tools.get_edges()[0]["edge_id"])),
            ("csvs — review queue + evidence packs",
             lambda: self._download_csvs()),
            ("charts — pattern PNG for every counterparty with an edge",
             lambda: self._download_charts()),
            ("pdf pack — build, open to review, approve for Fiona",
             lambda: self._pack_review()),
            ("client pack — pending drafts compiled to PDF for Maya",
             lambda: self._client_pack()),
            ("client site — open the client-facing page (streamlit)",
             lambda: self.agent.handle("client site")),
            ("download everything — all artifacts + open folder",
             lambda: self._download_all()),
        ])

    def _download_csvs(self):
        def all_evidence():
            for e in tools.get_edges():
                info = tools.explain(e["edge_id"])
                export.export_evidence(e, info["transactions"])
            return len(tools.get_edges())
        _progress([
            ("review_queue.csv",
             lambda: export.export_review_queue(tools.get_edges())),
            ("evidence packs", all_evidence),
            ("backtest_folds.csv",
             lambda: export.export_backtest(tools.run_backtest())),
        ])
        print(render.green(f"  downloaded → {os.path.abspath(export.EXPORTS)}"))
        if _confirm("open folder?"):
            _open_file(os.path.abspath(export.EXPORTS))
        return _POP

    def _download_charts(self):
        edges = tools.get_edges()
        paths = _progress([
            (f"pattern — {e['counterparty'][:22]}",
             (lambda e: lambda: tools.plot_pattern(e["counterparty"]))(e))
            for e in edges
        ] + [("backtest.png", tools.plot_backtest)])
        dirs = {os.path.dirname(os.path.abspath(p)) for p in paths if p}
        print(render.green(f"  downloaded → {' , '.join(sorted(dirs))}"))
        if _confirm("open folder?"):
            _open_file(os.path.abspath(export.CHARTS))
        return _POP

    def _pack_review(self):
        print(self.agent.pack())          # builds + opens the PDF
        if _confirm("approved — mark it ready for Fiona? (nothing is sent)"):
            export.log_approval("report.pdf")
            print(render.green("  logged in exports/approvals.csv — "
                               "still a draft until Fiona sends it"))
        return _POP

    def _client_pack(self):
        path = _progress([("client_drafts.pdf",
                           export.build_client_pack)])[0]
        print(render.green(f"  client pack → {path}"))
        _open_file(path)
        if _confirm("approved — mark it ready for Maya? (nothing is sent)"):
            export.log_approval("client_drafts.pdf")
            print(render.green("  logged in exports/approvals.csv — "
                               "still a draft until Fiona sends it"))
        return _POP

    def _download_all(self):
        edges = tools.get_edges()
        _progress([
            ("review_queue.csv",
             lambda: export.export_review_queue(edges)),
            ("evidence packs", lambda: [
                export.export_evidence(e, tools.explain(e["edge_id"])["transactions"])
                for e in edges]),
            ("backtest_folds.csv",
             lambda: export.export_backtest(tools.run_backtest())),
            ("pattern charts", lambda: [
                tools.plot_pattern(e["counterparty"]) for e in edges]),
            ("backtest.png", tools.plot_backtest),
            ("report.pdf", lambda: self.agent.pack()),
        ])
        print(render.green(f"  downloaded → {os.path.abspath('outputs')}"))
        if _confirm("open outputs folder?"):
            _open_file(os.path.abspath("outputs"))
        return _POP
