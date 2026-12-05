#!/usr/bin/env python
"""MIDEX web surface — the CLI's decision tree as a local page.

  python web.py          → http://localhost:8080
  midex web              (same thing via the launcher)

Zero extra dependencies: stdlib http.server + the same Agent and tools
the CLI drives. Chat is the interface; the queue rail is the decision
tree's edge list. Nothing is ever sent — approvals are logged, drafts
stay files.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

os.chdir(os.path.dirname(os.path.abspath(__file__)))
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

import src.render as render
import src.tools as tools
from src import export
from src.agent import Agent, ask_band
from src.llm import DevinCLI

ROOT = Path(__file__).resolve().parent
OUTPUTS = (ROOT / "outputs").resolve()
INDEX = ROOT / "web" / "index.html"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
ARTIFACT = re.compile(
    r"[^\s'\"]*outputs[\\/][^\s'\"]+\.(?:png|csv|pdf|md|eml)", re.I)

LLM = DevinCLI()
AGENT = Agent(LLM)
_LOCK = threading.Lock()          # one agent, one conversation

# On the web, the browser is the viewer — never pop OS windows server-side.
import src.agent as _agent_mod
_agent_mod._open_file = lambda path: None


def clean(text: str) -> str:
    return ANSI.sub("", text or "")


def attachments(text: str) -> list[dict]:
    """Turn artifact paths in a reply into /files/ links."""
    out = []
    for m in ARTIFACT.finditer(text):
        p = m.group(0)
        tail = p[p.lower().find("outputs"):]
        full = (ROOT / tail).resolve()
        if not full.is_file() or OUTPUTS not in full.parents:
            continue
        rel = full.relative_to(OUTPUTS).as_posix()
        out.append({
            "name": full.name,
            "url": f"/files/{rel}",
            "kind": "image" if full.suffix.lower() == ".png" else "file",
        })
    # dedupe by url
    seen, uniq = set(), []
    for a in out:
        if a["url"] not in seen:
            seen.add(a["url"])
            uniq.append(a)
    return uniq


def queue() -> list[dict]:
    return [{
        "id": e["edge_id"],
        "short": render.short_id(e["edge_id"]),
        "type": e["type"],
        "counterparty": e["counterparty"],
        "ev": e["expected_value"],
        "status": e["status"],
    } for e in tools.get_edges()]


def state() -> dict:
    return {
        "briefing": clean(AGENT.open_briefing()),
        "queue": queue(),
        "llm": f"devin -p ({LLM.model})" if LLM.available else "offline",
    }


def select(edge_id: str) -> str:
    edge = next((e for e in tools.get_edges()
                 if e["edge_id"] == edge_id), None)
    if edge is None:
        return f"No edge {edge_id}."
    AGENT.current = edge
    lo, hi = ask_band()
    return clean(render.edge_card(edge, lo, hi,
                                  spark=AGENT._spark(edge)))


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # SO_REUSEADDR on Windows allows a second bind on the same port —
    # that is exactly the zombie-server bug this guards against.
    allow_reuse_address = False


def _port_in_use(port: int) -> bool:
    import socket
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    # ------------------------------------------------------------- helpers

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return {}

    def log_message(self, *a):  # quiet
        pass

    # ------------------------------------------------------------- routes

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/state":
            with _LOCK:
                self._json(state())
        elif path.startswith("/files/"):
            rel = Path(unquote(path[len("/files/"):]))
            full = (OUTPUTS / rel).resolve()
            if full.is_file() and OUTPUTS in full.parents:
                c = {".png": "image/png", ".csv": "text/csv",
                     ".pdf": "application/pdf", ".eml": "message/rfc822",
                     ".md": "text/markdown"}.get(full.suffix.lower(),
                                                "application/octet-stream")
                self._send(200, full.read_bytes(), c)
            else:
                self._send(404, b"not found", "text/plain")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._body()
        if path == "/api/message":
            text = str(body.get("text", "")).strip()
            with _LOCK:
                try:
                    print(f"[msg] {text}", flush=True)
                    out = AGENT.handle(text)
                    print(f"[msg done] {text}", flush=True)
                    reply = "" if out == "__quit__" else clean(out)
                except BaseException as e:
                    import traceback
                    traceback.print_exc()
                    reply = f"  error running '{text}': {e}"
            self._json({"reply": reply, "attachments": attachments(reply)})
        elif path == "/api/select":
            with _LOCK:
                reply = select(str(body.get("edge_id", "")))
            self._json({"reply": reply})
        elif path == "/api/approve":
            item = str(body.get("item", "report.pdf"))
            export.log_approval(item)
            self._json({"ok": True,
                        "reply": f"  {item} approved — logged to "
                                 "exports/approvals.csv (nothing is sent)"})
        else:
            self._send(404, b"not found", "text/plain")


def main():
    port = int(os.environ.get("MIDEX_PORT", "8080"))
    url = f"http://localhost:{port}"
    print(render.logo())
    print(f"  midex web → {url}   (llm: "
          f"{'devin -p ' + LLM.model if LLM.available else 'offline'})")
    threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    if _port_in_use(port):
        print(f"  port {port} already in use — another midex web is "
              "probably running (or set MIDEX_PORT).")
        return
    try:
        Server(("127.0.0.1", port), Handler).serve_forever()
    except OSError as e:
        print(f"  port {port} unavailable: {e}")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
