# TASK D: Integration (start at 13:45)

Branch: main
Read CONTRACT.md first.

## Steps
1. Merge feat/engine, feat/forecast and feat/agent into main. Resolve conflicts.
2. Make src/tools.py use the real modules. Remove mock fallback from the demo path.
3. Fix any contract mismatches. Run all tests.
4. Run a full demo conversation on the real dataset:
   - open session (headline numbers shown),
   - review 3 edges: one dismissed with a reason, one confirmed with a drafted reminder,
     one where the agent asks for confirmation,
   - one what-if: the largest client delayed by 21 days.
   Fix anything that breaks.
5. Write DEMO_SCRIPT.md: the exact user messages that give the best demo, in order,
   and the key numbers shown (total at stake, skill at 7 days, flow hit rate, holdout).
6. Commit and push to main.

## Done when
`streamlit run app.py` runs the demo end to end on real data. Code freeze at 14:15.
