# Judging

> Transcribed from the BuilderBase judging page (screenshot, 5 Dec 2026).

## How judging works

1. **Enter one main track as a team.** You need at least three people to enter. Aim for three or four. A larger team can be at a scoring disadvantage. See *team size and judging*.
2. **Submit a working demo.** One person submits in BuilderBase by **15:00 London time**. Judges will usually score from the two-minute recording and may check the README. Put everything essential on screen so they can judge it without running the project. See *the submission instructions*.
3. **Judges assess each main track first.** Follow the rubric below for your track. If you enter a side challenge, show the ElevenLabs or n8n integration doing useful work in the same recording.
4. **Finalists present live.** The top three teams in each main track advance to the closing ceremony. Each has three minutes to demo and one minute for judges' questions. See *the event schedule*.

## What a strong product looks like

- **Give it a real job.** Name the person who would reach for it, the moment they need it and what's hard about their current process. Make one part of that process noticeably better.
- **Show that it works.** Run the product with an actual track input. Let judges see the result, check where it came from and see what the user can do next. Cut any screens that take time away from showing the working flow.
- **Try a second case.** Hand it to someone else or run it with a new input. Show what happens if something goes wrong. Name one thing you'd have to change to support more clients or payments.

## Avoid slop

Slop is a product that looks finished but can't do the job it claims to do. Common examples are generic dashboards with placeholder charts presented as live data, transaction lists with no way to check the underlying records, and buttons that say "Approved" without saving the decision. These weaken the evidence behind your score. Label anything you mocked.

A dashboard earns its place when it answers a specific question, such as *"Which payments need my attention today?"* Use the two minutes to show how the user gets an answer they can verify or takes an action that changes something.

**Example.** Give Fiona a review queue that opens the source record, explains why a transaction is flagged, and lets her approve it or request evidence. Show where her decision is recorded and what remains open.

## Scoring for Alfrd × Cognition

Judges give each of four questions a score from 1 to 5. They multiply each score by its weight, then add the four results for a total out of 5. **Working end to end and showing why the result can be trusted account for 60% of the total.** The three build levels in the brief describe scope. A reliable Level 1 can score highly.

| Question | Weight | What strong evidence looks like |
| --- | --- | --- |
| **Does it work?** | 30% | Start from an untouched file and take it through to a usable result. For a 5, run the same workflow on a new input from `this-week/` or an unfamiliar layout without a code change. |
| **Can you trust it?** | 30% | Open the row, page or message that supports a figure. For a 5, show the product catching a subtle issue, explaining the relevant UK rule, and asking the right person when the records leave a question open. |
| **Would someone pay for it?** | 20% | Name the user and buyer, when the task comes up, and what your product saves them. For a 5, point to something an accountant or business owner told you that changed what you built. |
| **Is it a step towards 2048?** | 20% | Show what becomes possible in the user's existing workflow. For a 5, show an original improvement that feels natural to use, like opening a result directly from the question that triggered it. |

**Worked example.** If the scores are 4 for working, 5 for trust, 3 for value and 4 for originality, the weighted result is `4 × 0.30 + 5 × 0.30 + 3 × 0.20 + 4 × 0.20 = 4.1` out of 5.
