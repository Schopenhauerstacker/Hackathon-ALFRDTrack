#!/usr/bin/env python
"""Bake a static snapshot of the MIDEX manager surface into docs/.

GitHub Pages serves static files only — the live agent can't run there.
This produces a self-contained showcase: same look, real data, demo
conversation, artifact links. The live demo stays `midex web` local.

  python build_static.py     → docs/index.html + docs/assets/*
"""
from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

os.chdir(os.path.dirname(os.path.abspath(__file__)))

import src.render as render
import src.tools as tools
from src.agent import Agent, ask_band

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
ANSI = re.compile(r"\x1b\[[0-9;]*m")

clean = lambda s: ANSI.sub("", s or "")


def main() -> None:
    agent = Agent()
    if ASSETS.exists():
        shutil.rmtree(ASSETS)
    (ASSETS / "charts").mkdir(parents=True)
    (ASSETS / "exports").mkdir(parents=True)
    (ASSETS / "drafts").mkdir(parents=True)

    # ---- queue + baked edge cards -------------------------------------
    edges = tools.get_edges()
    lo, hi = ask_band()
    queue, cards = [], {}
    for e in edges:
        queue.append({"id": e["edge_id"], "short": render.short_id(e["edge_id"]),
                      "type": e["type"], "counterparty": e["counterparty"],
                      "ev": e["expected_value"], "status": e["status"]})
        agent.current = e
        cards[e["edge_id"]] = clean(render.edge_card(
            e, lo, hi, spark=agent._spark(e)))

    # ---- a scripted demo conversation ---------------------------------
    top = queue[0]
    agent.current = next(e for e in edges if e["edge_id"] == top["id"])
    demo = [
        {"who": "agent", "text": clean(agent.open_briefing())},
        {"who": "user", "text": "next"},
        {"who": "agent", "text": cards[top["id"]]},
        {"who": "user", "text": "explain"},
        {"who": "agent", "text": clean(agent.explain_current())},
        {"who": "user", "text": "draft"},
        {"who": "agent", "text": clean(agent.draft("whatsapp"))},
    ]

    # ---- copy artifacts ------------------------------------------------
    for src, dst in [("outputs/charts", "charts"),
                     ("outputs/exports", "exports"),
                     ("outputs/drafts", "drafts")]:
        srcp = ROOT / src
        if srcp.is_dir():
            for f in srcp.iterdir():
                if f.is_file():
                    shutil.copy(f, ASSETS / dst / f.name)
    # real plots.py writes PNGs to outputs/ root
    for f in (ROOT / "outputs").glob("*.png"):
        shutil.copy(f, ASSETS / "charts" / f.name)
    pdf = ROOT / "outputs" / "report.pdf"
    if pdf.is_file():
        shutil.copy(pdf, ASSETS / "report.pdf")

    # list every artifact for the downloads section
    files = sorted(p.relative_to(ASSETS).as_posix()
                   for p in ASSETS.rglob("*") if p.is_file())

    data = {"queue": queue, "cards": cards, "demo": demo, "files": files}
    html = (ROOT / "web" / "static.html").read_text(encoding="utf-8")
    (DOCS / "index.html").write_text(
        html.replace("__MIDEX_DATA__",
                     json.dumps(data, ensure_ascii=False)),
        encoding="utf-8")
    print(f"baked -> docs/index.html "
          f"({len(queue)} edges, {len(files)} artifacts)")


if __name__ == "__main__":
    main()
