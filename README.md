# Analyst Desk — deepagents Fintech Demo

A conference-talk companion to the Fin repo's `Fraud Guard` LangGraph demo.
Where Fraud Guard shows a fraud-investigation pipeline built as hand-wired
LangGraph nodes/edges, Analyst Desk shows the same "watch an agent work"
beat through [`deepagents`](https://docs.langchain.com/oss/python/deepagents/overview) —
LangChain's higher-level agent harness built on top of LangGraph, with
built-in task planning, subagent delegation, a virtual filesystem, and
human-in-the-loop interrupts.

Given a ticker, the lead agent plans, delegates research to three
subagents, synthesizes an investment memo, and pauses for human approval
before finalizing it.

**Demo output for illustration only — not investment advice.**

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # then fill in OPENAI_API_KEY
```

`langgraph dev` also requires the LangGraph CLI: `pip install "langgraph-cli[inmem]"`
if you don't already have it.

## Run LangGraph Studio

```bash
langgraph dev
```

Opens a local Studio UI rendering the `analyst_desk` graph. Submit a
ticker (`COST` or `NVDA`), watch the lead agent's todo list populate,
watch three parallel `task` calls fan out to the subagents, watch it pause
at the `publish_memo` interrupt, approve, watch it finish.

## Run the CLI

The reliable path — `run.py` calls the agent directly in-process and
never touches the `langgraph dev` HTTP server, so it can't hit the
server hang described below:

```bash
python run.py COST
# or, to skip the interactive prompt:
python run.py NVDA --auto-approve
```

## Run the frontend

The visual bonus, if the server cooperates:

```bash
cd frontend
npm install
cp .env.example .env  # defaults to http://localhost:2024, matches langgraph dev
npm run dev
```

With `langgraph dev` running in another terminal, open the printed Vite
URL (typically `http://localhost:5173`). Type a request like "Research
COST and write an investment memo." into the chat box and send — watch
the plan, subagent delegations, and the approval card appear as chat
cards in order. Approve or reject the memo when prompted.

**Known issue:** `langgraph dev`'s in-memory server (single worker, not
built for concurrency — it says so in its own startup banner) can
deadlock mid-run on this subagent-heavy workload: the process stays
alive but stops responding to everything, including unrelated requests,
with no error and no further log output. Confirmed on the latest
available `langgraph-cli` (0.4.31) / `langgraph-api` (0.11.0) — not
something fixable in this repo's code. If it happens: kill and restart
`langgraph dev`. For anything where reliability matters more than the
visual, use the CLI above instead.

## Demo script

1. Open Studio, walk through the graph: lead agent, `task` tool, three
   subagents, `publish_memo`.
2. Type "Research COST and write an investment memo." — watch the plan
   card populate, the fan-out to all three subagents render as
   delegation cards, then the pause at the memo approval card. Approve
   it, watch the memo finish.
3. Type "Research NVDA and write an investment memo." — same flow,
   compare how the memo differs given NVDA's very different
   growth/valuation/risk profile versus COST.
4. Type "Research COST and write an investment memo." again. At the
   memo approval card, reject with feedback, e.g. "hedge the stance
   more." Watch the lead retry and re-request approval.
5. After approving, run `git diff memory/AGENTS.md` in a terminal next
   to Studio/CLI — show the new line the lead saved via
   `save_house_preference`, a dedicated append-only tool (a live test run
   showed that asking the model to hand-edit the file via the generic
   `edit_file` tool was unreliable — sometimes a no-op, once outright
   corrupted the file).
6. Recap: `deepagents` gives you planning, delegation, a filesystem,
   skills, memory, and approval gates out of the box — the same
   primitives Fraud Guard wired by hand as explicit LangGraph nodes and
   an `interrupt_before`.

**Before the next take:** run `git checkout memory/AGENTS.md` to reset
memory to its seeded baseline — otherwise repeated demo runs compound
each other's learned preferences.

## Architecture

```
                    ┌───────────────────────┐
                    │   Lead Research Agent │  create_deep_agent(...)
                    │   (write_todos, plans)│
                    └───────────┬───────────┘
                                │  task() delegates
              ┌─────────────────┼─────────────────┐
              ▼                 ▼                 ▼
     ┌────────────────┐ ┌────────────────┐ ┌────────────────────┐
     │ Filings Analyst │ │ News/Sentiment │ │ Financials Analyst │
     │ (10-K/10-Q read)│ │    Analyst     │ │  (ratios, trends)  │
     └────────┬────────┘ └────────┬───────┘ └──────────┬─────────┘
              └──────────────────┴────────────────────┘
                                ▼
                    lead writes each finding to
                    /findings/*.md (write_file, record only),
                    reads the memo-house-style skill (read_file),
                    synthesizes the memo from the findings
                    it already has
                                ▼
                    interrupt_on publish_memo
                    (human approves/rejects in CLI/Studio)
                                ▼
                    memo/<TICKER>.md written, run ends
```

Subagents report their finding as the text they return from the `task`
call — the lead uses that text directly for synthesis rather than
reading it back from disk, to keep the final model call's context
smaller (a live run once needed 43K tokens for that call against a 30K
TPM cap — re-reading findings already held in context was pure
duplication). The lead still writes findings to `/findings/*.md` for
the record and reads the skill file, exercising both `write_file` and
`read_file` — `deepagents` only attaches those tools to the main agent
automatically, not to subagents.

## Project structure

```
requirements.txt / pyproject.toml   # deps, pytest config
.env.example                        # OPENAI_API_KEY
langgraph.json                      # LangGraph Studio config
agent.py                            # create_deep_agent(...), subagent configs, interrupt_on
tools.py                            # read_filing/read_news/read_financials/compute_ratios/publish_memo
run.py                              # CLI harness
data/snapshots/
  COST/filing_10k.md, news.md, financials.json
  NVDA/filing_10k.md, news.md, financials.json
skills/memo-house-style/SKILL.md   # progressive-disclosure memo formatting rules
memory/AGENTS.md                   # persistent house preferences, editable by the agent
frontend/                          # React (Vite/TS) demo UI, talks to langgraph dev via useStream()
docs/superpowers/specs/
  2026-07-11-analyst-desk-deepagents-design.md
docs/superpowers/plans/
  2026-07-11-analyst-desk-deepagents.md
```
