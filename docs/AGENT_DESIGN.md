# Agent design

## The steps

| Step | Made by | What happens |
|---|---|---|
| Planner | AI model | Chooses which checks to run, in at most 3 rounds. Unknown check names are refused and recorded |
| Checks | Code | Run what was chosen, then anything the planner skipped. A model cannot hide a risk by leaving out a check |
| Analyst | AI model | Gets the results and the list of risks to cover, and writes the brief |
| Critic | Code | Accepts the draft, or sends it back once with the reasons. A second refusal ends the run without a brief |
| Your decision | Person | The run pauses (LangGraph `interrupt`) until you approve, edit or reject. Items without a decision are left out |

## The six checks

All are in `src/scrum_agent/tools.py`.

| Check | Rule |
|---|---|
| `find_aging_items` | Work in progress older than the team's 85th percentile cycle time, in calendar days |
| `find_blocked_items` | Unfinished items marked as blocked |
| `detect_dependency_risks` | The other item is blocked, not started, in another team, missing, or part of a circle |
| `get_sprint_snapshot` | Progress and work in progress. The projection extends the average pace per working day |
| `extract_standup_signals` | Sentences with "waiting on", "blocked by" or "still" |
| `compare_to_yesterday` | Items added, removed, moved, blocked, unblocked or finished |

## What the critic refuses

All in `src/scrum_agent/brief.py`:

- an item without evidence, or with evidence that doesn't exist
- a ticket that is not on the board
- a number in digits that no check calculated, and every percentage
- a high alarm, or a "calculated" item, when the cited checks found no risk
- words that claim certainty ("root cause", "guaranteed") or blame ("careless")

If the draft passes but misses a risk, the model gets one chance to add it. What is still missing is shown to you above the brief.

Your own edits must follow the evidence, ticket and wording rules too. You may use your own numbers.

## What the model gets to see

`src/scrum_agent/prompts.py` decides this: sprint dates and goal, ticket ids, titles, teams, states, and the results of the checks. It never gets speaker names, the full stand-up notes, or the answer key of the sample sprints. Text that looks like an instruction is replaced before it is sent.

## Where the code is

| Part | Path |
|---|---|
| Graph and runner | `src/scrum_agent/graph.py`, `runner.py` |
| Models: rule-based, recorded, live | `src/scrum_agent/llm/` |
| API and storage | `src/scrum_agent/api.py`, `store.py` |
| Web page | `web/src/app/page.tsx` |
