# Treasury Agent

A conversational treasury agent built like a quant fund. It finds small patterns in bank flows
(duplicate payments, silent price increases, clients paying later, pattern breaks), ranks them by
expected value, asks the user when unsure, learns from every answer, drafts messages for approval,
and answers what-if questions on the cash forecast.

ALFRD Hackathon, Alfrd x Cognition track, London, 5 December 2026.

## How we work (3 people, 3 Devin sessions in parallel)

| Task | File | Branch | Owner |
|---|---|---|---|
| A. Detection engine | tasks/TASK_A_engine.md | feat/engine | Louis |
| B. Forecast, what-if, backtest | tasks/TASK_B_forecast.md | feat/forecast | Teammate 2 |
| C. Agent and chat app | tasks/TASK_C_agent.md | feat/agent | Teammate 3 |
| D. Integration (at 13:45) | tasks/TASK_D_integration.md | main | Teammate 3 |

Every Devin session must read CONTRACT.md first. Function names and data formats in
CONTRACT.md are shared by all tasks and must not change without telling the team.

## Run

    pip install -r requirements.txt
    export LLM_API_KEY=...
    streamlit run app.py

## Timeline

- Code freeze 14:15
- Demo video recorded 14:15 to 14:45
- Submission on BuilderBase by 14:50 (deadline 15:00)

## Idle cash backtest

The six-month backtest would have earned £275.43 in interest at an assumed 4.5%.<br>
Available cash would have gone below zero in 6 of 20 investments.<br>
The agent therefore does not recommend investing idle cash.

## Next steps

- a minimum buffer floor before any investment
