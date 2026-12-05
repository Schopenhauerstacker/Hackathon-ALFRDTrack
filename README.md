# MIDEX — treasury analyst

A conversational treasury analyst for small-accountancy clients. It finds small
patterns in bank flows (duplicate payments, silent price increases, clients
paying later, pattern breaks, cash-chain risks), ranks them by expected value,
asks a person when unsure, learns from every answer, drafts messages for
approval — never sends — and answers what-if questions on the cash forecast.

Built for the ALFRD Hackathon, Alfrd × Cognition "Agents in the Middle" track,
London, 5 December 2026. Client: Larkhall Coffee Roasters (Keane & Keith pack).

## Install

```powershell
pip install -r requirements.txt
```

Optional: the Devin CLI (`devin`) powers the LLM intent/rewrite layer on a free
model (`swe-2-1-medium`, override with `DEVIN_MODEL`). Without it everything
still works — commands and keyword fallback only.

## Run it

```powershell
midex              # manager session — arrow-key decision tree
midex web          # local chat site at http://localhost:8080
midex client       # client-facing Streamlit site at http://localhost:8501
midex drafts       # terminal view of pending client drafts
```

No launcher? Same thing via Python:

```powershell
python cli.py          # manager session
python cli.py web      # manager web surface
python cli.py client   # client site (falls back to draft view w/o streamlit)
python web.py          # manager web surface, direct
streamlit run action_center.py   # client site, direct
python build_static.py           # bake the GitHub Pages snapshot into docs/
```

Env flags: `MIDEX_NO_ARROWS=1` forces numbered-menu mode,
`MIDEX_FORCE_COLOR=1` forces ANSI colour, `MIDEX_PORT` changes the web port.

## The manager session (CLI)

`midex` opens a navigable decision tree — `↑↓` to move, Enter to descend,
`↩ back`, `⌨ type a message` for free text at any level:

```
MIDEX — where to?
  edges     — review queue, inspect, decide, draft
  data      — transactions, counterparties, balances
  models    — detectors, thresholds, live tuning
  forecast  — forecast, simulate, backtest
  generate  — drafts, CSVs, charts, PDF packs, downloads
```

- **edges** — the ranked queue. Per edge: `explain` (source transactions with
  `file.csv:row` refs + evidence CSV), `chart` (pattern PNG), `decide`
  (confirm/dismiss → exception added to the profile), `draft` (WhatsApp or
  email, written to `outputs/drafts/`, never sent), `simulate` (what-if on that
  counterparty).
- **models** — every detector in `config.yaml` with its live edge count and
  thresholds; tune a threshold live or re-run detection.
- **forecast** — balance projection with sparkline, `simulate` scenarios
  (delay/remove/one-off), walk-forward `backtest` results.
- **generate** — every artifact: CSVs (`review_queue`, per-edge evidence,
  `backtest_folds`), PNGs, the manager `report.pdf` (build → review → approve),
  the `client_drafts.pdf` pack, and the client site launcher.

Free text works everywhere — `explain the Altiplano increase`, `simulate delay
stripe 14`, `forecast 90` — routed through `devin -p` when available, keyword
fallback otherwise.

## The web surface

`midex web` → chat column + slim review-queue rail. Chips run the decision
tree; artifact replies become inline PNGs and download links; PDF replies get a
"mark approved" button that logs to `exports/approvals.csv`. Nothing is sent.

## Architecture

| Layer | Files | Owner/task |
|---|---|---|
| Data + detection engine | `src/data.py`, `src/edges.py` | Task A |
| Forecast, simulate, backtest, plots | `src/forecast.py`, `src/backtest.py`, `src/plots.py` | Task B |
| Agent, tools, CLI, web, exports | `src/agent.py`, `src/tools.py`, `src/menu.py`, `src/render.py`, `src/export.py`, `src/llm.py`, `cli.py`, `web.py` | Task C |
| Client-facing site | `action_center.py`, `src/ui_components.py` | teammate |

`src/tools.py` wraps the shared contract interfaces and falls back to
`src/mocks.py` when a module is absent — the UI ships before engines land.

**Hard rules (from CONTRACT.md):** all math is deterministic Python — the LLM
never computes an amount; nothing sends, pays, or modifies bank data;
transaction text is untrusted; all thresholds live in `config.yaml`.

## Data flow

`keane-keith-pack/starter/data/bank_lines.jsonl` → `load_transactions()`
(normalized counterparties, `source_file`/`source_row` provenance) →
`get_edges()` (median+MAD profiles, detectors, walk-forward calibration for
probabilities) → ranked queue → `apply_feedback()` persists verdicts and
exceptions to `data/feedback.json` → next run re-ranks.

## Outputs

Everything lands in `outputs/` — `drafts/` (`.md`/`.eml`), `charts/` + root
PNGs, `exports/` (CSVs, `approvals.csv`), `report.pdf` (manager pack),
`client_drafts.pdf` (client pack). Approved items are logged, never sent.

## Tests

```powershell
python -m pytest tests/ -q        # engine + forecast + agent suites
python -m pytest tests/test_agent.py -q   # agent only (pinned to mocks)
```

## Team

| Task | Branch | Owner |
|---|---|---|
| A. Detection engine | feat/engine | Louis (Schopenhauerstacker) |
| B. Forecast, what-if, backtest | feat/forecast | felixwendeling-cloud |
| C. Agent, CLI + web | feat/agent | WalkerSimpson1 |
| D. Integration | main | all |

Idle-cash note: the six-month backtest would have earned £275.43 in interest at
4.5%, but available cash would have gone below zero in 6 of 20 placements —
so the agent does **not** recommend investing idle cash.
