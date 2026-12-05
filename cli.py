#!/usr/bin/env python
"""Treasury agent CLI — two audiences, one agent.

  python cli.py            manager session (Fiona/Tom): walks edges, asks
                           when unsure, exports evidence CSVs + PNG charts,
                           writes client drafts to outputs/drafts/
  python cli.py client     the client's view: what Maya would see on her
                           phone, plus the draft files waiting for approval

LLM glue runs through `devin -p` (model via DEVIN_MODEL env, default a free
swe-2-1). If devin is unreachable the CLI keeps working on commands only.
"""
from __future__ import annotations

import os
import sys

# anchor cwd to the project root so `standin` works from any directory;
# must run before src imports (agent.py reads config.yaml at import)
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from src import export, render
from src.agent import Agent
from src.llm import DevinCLI

BANNER = r"""
  ╔═══════════════════════════════════════════════════════════╗
  ║                                                           ║
  ║   ███████╗████████╗ █████╗ ███╗   ██╗██████╗     ██╗███╗  ║
  ║   ██╔════╝╚══██╔══╝██╔══██╗████╗  ██║██╔══██╗    ██║████╗ ║
  ║   ███████╗   ██║   ███████║██╔██╗ ██║██║  ██║    ██║██╔██╗║
  ║   ╚════██║   ██║   ██╔══██║██║╚██╗██║██║  ██║    ██║██║╚█║║
  ║   ███████║   ██║   ██║  ██║██║ ╚████║██████╔╝    ██║██║ ╚█║
  ║   ╚══════╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═══╝╚═════╝     ╚═╝╚═╝  ║
  ║                                                           ║
  ║   treasury analyst · not a dashboard                      ║
  ║   Larkhall Coffee Roasters · Keane & Keith                ║
  ╚═══════════════════════════════════════════════════════════╝
"""


def manager_session() -> None:
    from src.menu import Navigator
    llm = DevinCLI()
    agent = Agent(llm)
    print(BANNER)
    print(render.dim(f"  llm: {'devin -p (' + llm.model + ')' if llm.available else 'offline — menus only'}"))
    Navigator(agent).run()
    print(render.dim("session closed — drafts in outputs/drafts/, "
                     "csvs in outputs/exports/"))


def client_view() -> None:
    """What Maya sees: pending drafts rendered as her phone would."""
    import glob
    import os

    print(BANNER)
    print(render.bold("  CLIENT VIEW — Larkhall Coffee Roasters (Maya)\n"))
    drafts = sorted(glob.glob(os.path.join(export.DRAFTS, "*")),
                    key=os.path.getmtime)
    if not drafts:
        print("  No drafts yet. Run a manager session and `draft` first.")
        return
    for path in drafts:
        print(render.dim(f"  ─ {os.path.basename(path)}"))
        with open(path, encoding="utf-8") as f:
            body = f.read()
        if path.endswith(".md"):
            body = "\n".join(
                l for l in body.splitlines()
                if not l.startswith(("<!--", "**To:**"))
            ).strip()
            print(render.whatsapp_frame(body))
        else:
            print("  " + body.replace("\n", "\n  "))
        print(render.yellow("  status: AWAITING APPROVAL\n"))


def main() -> None:
    # anchor cwd to the project root so `standin` works from any directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    mode = sys.argv[1] if len(sys.argv) > 1 else "manager"
    if mode == "client":
        client_view()
    else:
        manager_session()


if __name__ == "__main__":
    main()
