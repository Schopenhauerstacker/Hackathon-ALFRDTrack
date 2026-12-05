# UI integration guide (for Task D)

All UI pieces live in `src/ui_components.py`. Preview them with `streamlit run demo_ui.py`.
The theme is in `.streamlit/config.toml` and is picked up automatically by `streamlit run app.py`.

## 1. Imports and page setup (top of app.py)

```python
from src.ui_components import (
    inject_css, render_header_metrics, render_alert_inbox,
    render_edge_detail, render_draft, render_cash_ladder, format_money,
)

st.set_page_config(page_title="Treasury Agent", page_icon="💷", layout="wide")  # must be the first st call
inject_css()                                                                       # right after set_page_config
```

`layout="wide"` cannot be set in config.toml, so keep the `set_page_config` call.

## 2. Header (once per run, above everything)

```python
edges = tools.get_edges()                 # ranked edges, may include status "dismissed"
summary = tools.backtest_summary()
render_header_metrics(edges, summary, headline_total=None)
```

Pass `headline_total` if the agent's opening message uses a different total, so both numbers match.
Missing backtest keys show "n/a". Keys read: `flow_hit_rate` / `flow_hit_rate_2d` and `skill_7d`,
at top level or under `mean` / `holdout`.

Insufficient-data edges (from `get_insufficient_data_edges()`) can be appended to `edges`: they keep
`calibration_status == "insufficient data"` and no probability, and the card shows a chip instead of a bar.

## 3. Two-column layout: inbox left (35%), chat right (65%)

Replace the current sidebar edge list with:

```python
left, right = st.columns([0.35, 0.65], gap="large")
with left:
    st.markdown("#### Alert inbox")
    with st.container(height=720, border=False):
        render_alert_inbox(edges, on_discuss)
with right:
    st.markdown("#### Conversation")
    chat = st.container(height=720, border=False)
    with chat:
        ...  # existing loop over st.session_state.messages with st.chat_message
```

Keep `st.chat_input(...)` at the top level of the script (outside the columns) so it stays pinned at the
bottom of the page.

## 4. "Discuss" pushes a message into the chat

```python
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

def on_discuss(edge_id: str) -> None:
    # Runs as a button callback, before the rerun.
    st.session_state.pending_prompt = f"Tell me about alert {edge_id}"
    st.session_state.selected_edge_id = edge_id

prompt = st.chat_input("Ask the agent…") or st.session_state.pending_prompt
st.session_state.pending_prompt = None
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    # ... call the agent exactly as for a typed message, append its reply ...
```

The callback only stores the text. The normal chat code path then handles it like a typed message, so
the agent calls `explain(edge_id)` through its tools. Do not call the LLM inside the callback.

## 5. Inside assistant messages

Store extra fields on each assistant message in `st.session_state.messages` and render them in the chat loop:

```python
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("edge_id"):                                  # message presenting an edge
            edge = next((e for e in edges if e["edge_id"] == msg["edge_id"]), None)
            with st.expander("Evidence: source lines and chart"):
                render_edge_detail(edge, transactions_df)       # transactions_df = load_transactions()
        if msg.get("draft"):                                    # result of draft_message
            render_draft(msg["draft"])
        if msg.get("cash_ladder"):                              # result of the cash_optimization tool
            render_cash_ladder(msg["cash_ladder"])
```

- `render_edge_detail` resolves `source.row` from `edge["stats"]["source_rows"]`, else from the
  `source_row` column of `transactions_df`. It shows the pattern chart if `edge["stats"]` holds a path
  to an existing PNG (for example set `edge["stats"]["plot_path"] = plots.plot_pattern(counterparty)`).
- `render_draft` replaces the old code-block draft; it always shows "Awaiting approval, not sent".
- `render_cash_ladder(result)` expects:

```python
{
  "currency": "GBP",
  "rungs": [{"horizon_days": 90, "amount": 15000.0, "rate": 0.0425, "estimated_gain": 157.19}, ...],
  "buffer": 14250.0,
  "buffer_method": "0.5 × average monthly outflow, config.yaml",
  "total_gain": 175.38,                 # optional, else summed from rungs
}
```

`estimated_gain` is optional: if missing it is computed as amount × rate × days / 365 for display only.
Prefer passing the gain computed by the deterministic tool. `ladder` is accepted as an alias of `rungs`.

## 6. Money formatting

Use `format_money(value, currency="GBP")` everywhere in app.py: `£1,234.56`, `$1,234.56`, "n/a" for missing values.
