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

```bash
python run.py COST
# or, to skip the interactive prompt:
python run.py NVDA --auto-approve
```

## Demo script

1. Open Studio, walk through the graph: lead agent, `task` tool, three
   subagents, `publish_memo`.
2. Submit `COST` — watch the plan populate, the fan-out to all three
   subagents, then the pause at `publish_memo`. Approve it, watch the
   memo finish.
3. Submit `NVDA` — same flow, compare how the memo differs given NVDA's
   very different growth/valuation/risk profile versus COST.
4. Recap: `deepagents` gives you planning, delegation, a filesystem, and
   approval gates out of the box — the same primitives Fraud Guard wired
   by hand as explicit LangGraph nodes and an `interrupt_before`.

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
                    /findings/*.md (write_file),
                    reads them back (read_file),
                    synthesizes the memo
                                ▼
                    interrupt_on publish_memo
                    (human approves/rejects in CLI/Studio)
                                ▼
                    memo/<TICKER>.md written, run ends
```

Subagents report their finding as the text they return from the `task`
call — the lead is what actually exercises the virtual filesystem
(`read_file`/`write_file`), since `deepagents` only attaches those tools
to the main agent automatically, not to subagents.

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
docs/superpowers/specs/
  2026-07-11-analyst-desk-deepagents-design.md
docs/superpowers/plans/
  2026-07-11-analyst-desk-deepagents.md
```
