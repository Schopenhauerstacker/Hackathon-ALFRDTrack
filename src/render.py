"""Terminal rendering. Plain ANSI — no extra deps, projector-safe."""
from __future__ import annotations

import os
import sys

_SUPPORTS = sys.stdout.isatty() and os.environ.get("TERM", "") != "dumb"

def _c(code: str, s: str) -> str:
    return f"\033[{code}m{s}\033[0m" if _SUPPORTS else s

def bold(s):    return _c("1", s)
def dim(s):     return _c("2", s)
def red(s):     return _c("31", s)
def green(s):   return _c("32", s)
def yellow(s):  return _c("33", s)
def cyan(s):    return _c("36", s)

LINE = "─" * 64


def _rgb(r: int, g: int, b: int, s: str) -> str:
    if not (_SUPPORTS or os.environ.get("MIDEX_FORCE_COLOR") == "1"):
        return s
    return f"\033[38;2;{r};{g};{b}m{s}\033[0m"


def _lerp3(t: float, stops: list[tuple]) -> tuple:
    """Multi-stop RGB interpolation, t in [0,1]."""
    if t <= 0:
        return stops[0]
    if t >= 1:
        return stops[-1]
    seg = t * (len(stops) - 1)
    i = int(seg)
    f = seg - i
    return tuple(round(a + (b - a) * f) for a, b in zip(stops[i], stops[i + 1]))


def logo() -> str:
    """MIDEX where M·I·D are the candle bodies — wicks run through the
    word, top and bottom, in a sky→emerald→lime gradient. EX trails off
    plain: the middle of the word is the chart."""
    rows = [
        "  │   │   │",
        "  M   I   D   E X",
        "  │   │   │",
    ]
    stops = [(56, 189, 248), (52, 211, 153), (190, 242, 100)]
    chart_end = 13                        # cols ≥ this are the plain "EX"
    w = chart_end
    out = []
    for row in rows:
        line = ""
        for i, ch in enumerate(row):
            if ch == " ":
                line += ch
                continue
            if i >= chart_end:
                line += dim(ch)
                continue
            c = _lerp3(min(1.0, i / w), stops)
            if ch == "│":
                c = tuple(round(v * 0.6) for v in c)
            else:
                ch = f"\033[1m{ch}" if _SUPPORTS else ch   # bold bodies
            line += _rgb(*c, ch)
        out.append(line)
    out.append("")
    out.append("      " + dim("treasury analyst · agents in the middle"))
    out.append("      " + dim("Larkhall Coffee Roasters · Keane & Keith"))
    return "\n".join(out)


def short_id(edge_id) -> str:
    """Real engine IDs are long hashes — show a short prefix like git."""
    return str(edge_id)[:8]


def status_tag(s: str) -> str:
    return {"open": yellow(s), "confirmed": green(s),
            "dismissed": dim(s)}.get(s, s)


def money(x: float) -> str:
    sign = "-" if x < 0 else ""
    return f"{sign}£{abs(x):,.2f}"


def sparkline(values, label: str = "") -> str:
    """Inline unicode trend — texture, not evidence."""
    ticks = "▁▂▃▄▅▆▇█"
    vals = list(values)
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    if hi == lo:
        bars = ticks[3] * len(vals)
    else:
        bars = "".join(ticks[round((v - lo) / (hi - lo) * 7)] for v in vals)
    tag = f"  {dim(label)}" if label else ""
    return f"  {bars}{tag}"


def confidence_tag(p: float, ask_min: float, ask_max: float) -> str:
    if p >= ask_max:
        return green(f"confidence {p:.0%} — will assert")
    if p >= ask_min:
        return yellow(f"confidence {p:.0%} — will ask")
    return red(f"confidence {p:.0%} — low, ask required")


def briefing(total_ev: float, n_open: int, bt: dict) -> str:
    return "\n".join([
        LINE,
        bold("  TREASURY BRIEFING — Larkhall Coffee Roasters"),
        LINE,
        f"  Expected value at stake : {bold(money(total_ev))}",
        f"  Open edges              : {n_open}",
        f"  Backtest skill (7d)     : {bt.get('skill_7d', 'n/a'):.2f}" if isinstance(bt.get('skill_7d'), float) else f"  Backtest skill (7d)     : {bt.get('skill_7d','n/a')}",
        f"  Flows within 2 days     : {bt.get('flow_hit_rate_2d', 'n/a'):.0%}" if isinstance(bt.get('flow_hit_rate_2d'), float) else f"  Flows within 2 days     : {bt.get('flow_hit_rate_2d','n/a')}",
        (f"  Folds / holdout skill  : {bt.get('n_folds')} / "
         f"{bt.get('holdout_skill_7d'):.2f}"
         if isinstance(bt.get('holdout_skill_7d'), float)
         else f"  Patterns / retired      : {bt.get('n_patterns','?')} / "
              f"{bt.get('n_retired','?')}"),
        LINE,
    ])


def edge_card(edge: dict, ask_min: float, ask_max: float,
              spark: str = "") -> str:
    lines = [
        LINE,
        f"  {bold(short_id(edge['edge_id']))} · "
        f"{cyan(edge['type'].replace('_', ' '))} · "
        f"{edge['counterparty']}",
        f"  at stake {money(edge['amount_at_stake'])}  ×  {edge['probability']:.0%}"
        f"  =  EV {bold(money(edge['expected_value']))}   "
        f"[{confidence_tag(edge['probability'], ask_min, ask_max)}]",
    ]
    if spark:
        lines.append(spark)
    for fact in edge.get("explanation_facts", []):
        lines.append(f"    • {fact}")
    lines.append(LINE)
    return "\n".join(lines)


def evidence_table(transactions) -> str:
    has_ref = "source_file" in transactions.columns
    head = f"  {'tx_id':<24}{'date':<12}{'amount':>12}  description"
    if has_ref:
        head += "  source"
    rows = [head, "  " + "-" * (len(head) + 20)]
    for _, r in transactions.iterrows():
        line = (f"  {r['tx_id']:<24}{str(r['date'].date()):<12}"
                f"{money(float(r['amount'])):>12}  {r['description']}")
        if has_ref:
            f, row = r.get("source_file"), r.get("source_row")
            if f:
                line += dim(f"  {f}:{row}" if row else f"  {f}")
        rows.append(line)
    return "\n".join(rows)


def whatsapp_frame(body: str) -> str:
    """Render a draft the way the client sees it — a phone-shaped bubble."""
    width = 46
    words, lines, cur = body.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    top = "  ┌" + "─" * (width + 4) + "┐"
    out = [dim("  Maya's phone (preview — not sent)"), top]
    out += [f"  │  {l:<{width}}  │" for l in lines]
    out.append("  └" + "─" * (width + 4) + "┘")
    return "\n".join(out)


def help_text() -> str:
    return "\n".join([
        bold("Commands"),
        "  next                  next open edge, highest EV first",
        "  explain               source transactions + stats for current edge",
        "  confirm|dismiss [why] verdict on current edge (dismiss may add an exception)",
        "  draft [email]         write a WhatsApp (or email) draft file — never sends",
        "  chart                 save + open pattern PNG for current counterparty",
        "  simulate ...          what-if, e.g. `simulate delay Nunhead Steam 21`",
        "  backtest              headline numbers + export folds CSV + chart",
        "  pack                  compile outputs/report.pdf — the manager's pack",
        "  export                write review_queue.csv + evidence CSVs",
        "  queue                 all edges ranked",
        "  client                preview the client's view of the latest draft",
        "  help | quit",
        "",
        dim("Free text also works — it's routed through `devin -p` for intent,"),
        dim("with a keyword fallback if the model is unreachable."),
    ])
