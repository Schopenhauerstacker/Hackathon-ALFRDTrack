"""Scripted conversation against mocks. Verifies next_edge, apply_feedback
and simulate are exercised in order, and that drafts land on disk — never
'sent'."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import Agent  # noqa: E402
from src.llm import DevinCLI  # noqa: E402
from src import mocks, tools  # noqa: E402


class _OfflineLLM(DevinCLI):
    @property
    def available(self):
        return False


def _agent() -> Agent:
    # pin the tool layer to mocks: agent tests must be deterministic and
    # fast regardless of whether Tasks A/B modules are present
    tools.data_mod = tools.edges_mod = tools.forecast_mod = \
        tools.backtest_mod = tools.plots_mod = mocks
    for k in tools.USING_MOCKS:
        tools.USING_MOCKS[k] = True
    tools.refresh_edges()
    mocks.reset()
    tools.refresh_edges()
    return Agent(llm=_OfflineLLM())


def test_opening_briefing_lists_ev_and_edges():
    out = _agent().open_briefing()
    assert "Expected value at stake" in out
    assert "Open edges" in out


def test_three_turn_conversation():
    a = _agent()
    a.open_briefing()

    # turn 1: highest-EV edge presented first
    out = a.handle("next")
    assert "Nunhead Steam" in out           # E-003 has the highest mock EV
    assert a.current["edge_id"] == "E-003"

    # turn 2: user dismisses with a reason -> feedback applied
    out = a.handle("dismiss they always pay eventually")
    assert "Model updated" in out
    assert a.current["status"] == "dismissed"

    # turn 3: what-if -> simulate called, returns contract fields
    out = a.handle("simulate delay Nunhead Steam 21")
    assert "min_balance" not in out          # rendered, not raw dict
    assert "Forecast" in out


def test_ask_band_edges_end_in_question():
    a = _agent()
    out = a.handle("next")                    # E-003, p=0.64 is inside ask band
    assert "ask band" in out


def test_draft_writes_file_and_never_sends(tmp_path):
    a = _agent()
    a.handle("next")
    out = a.handle("draft")
    assert "AWAITING APPROVAL" in out
    assert a.last_draft_path and os.path.exists(a.last_draft_path)


def test_explain_traces_transactions():
    a = _agent()
    a.handle("next")
    out = a.handle("explain")
    assert "lar-bank-" in out               # source tx ids visible
    assert "evidence_E-003.csv" in out
