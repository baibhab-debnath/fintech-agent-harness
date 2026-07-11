# Analyst Desk — deepagents Fintech Demo

## Purpose

A conference-talk demo companion to the Fin repo's `Fraud Guard` LangGraph
demo. Where Fraud Guard shows a fraud-investigation pipeline built as
hand-wired LangGraph nodes/edges, Analyst Desk shows the same "watch an agent
work" beat through [`deepagents`](https://docs.langchain.com/oss/python/deepagents/overview) —
LangChain's higher-level agent harness built on top of LangGraph, with
built-in task planning, subagent delegation, a virtual filesystem, and
human-in-the-loop interrupts.

Scenario: given a stock ticker, the agent researches the company and
produces a short investment memo, delegating research to three subagents
before pausing for human approval on the final artifact.

**Every memo carries a footer disclaimer:** *"Demo output for illustration
only — not investment advice."* This is a framework demo, not a research
product; no scenario should be read as real financial guidance.

## Non-goals

- Live API calls during the demo (network flakiness kills live talks).
- A polished Streamlit UI — the harness is Studio/CLI-first (see Demo
  harness below). A UI can be added later if the talk format changes.
- Real-time or exact-to-the-cent financial data. Snapshot figures are
  illustrative and approximate, clearly dated, sourced from public filings.
- Support for arbitrary tickers — only the two scripted companies below are
  wired with snapshot data.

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
                    (each returns one compressed
                     finding written to /findings/*.md)
                                ▼
                    ┌───────────────────────┐
                    │  Lead synthesizes into │
                    │  /memo/<ticker>.md     │
                    └───────────┬───────────┘
                                ▼
                    interrupt_on write to /memo/**
                    (human approves/edits in CLI/Studio)
                                ▼
                    finalized memo written, run ends
```

### Lead agent

Single `create_deep_agent()` instance. Holds the `write_todos` plan and the
three `SubAgent` configs. It never reads raw source snapshot files directly
— it only delegates via `task()` and reads back the compressed findings the
subagents write to the virtual filesystem, then synthesizes the memo.

### Subagents

Each is a `SubAgent` config (name, description, system prompt, restricted
toolset) spawned ephemerally by the `task` tool — the deepagents equivalent
of the fraud demo's parallel specialist fan-out, but framework-managed
instead of hand-wired LangGraph nodes/edges.

- **Filings Analyst** — tools: `read_filing(ticker)`. Extracts business
  description, key risk factors, and MD&A highlights from the local 10-K
  snapshot. Writes `/findings/filings.md`.
- **News/Sentiment Analyst** — tools: `read_news(ticker)`. Summarizes recent
  narrative/sentiment from the local news snapshot. Writes
  `/findings/news.md`.
- **Financials Analyst** — tools: `read_financials(ticker)`,
  `compute_ratios(financials)`. Computes margin/growth/leverage ratios in
  Python (not LLM arithmetic) from the local financials snapshot. Writes
  `/findings/financials.md`.

### Virtual filesystem

Backed by local disk under a per-run workspace directory
(`workspace/<run_id>/`). Subagents write their findings under `/findings/`;
the lead reads them back and writes the synthesized memo to
`/memo/<ticker>.md`.

### Human-in-the-loop

`interrupt_on` is configured on the tool call that writes to `/memo/**`,
mirroring the fraud demo's `human_review` pause. The run stops before the
memo is finalized; a human approves (or requests edits) via the CLI prompt
or Studio's resume control. Approving resumes the run to completion.

## Data & tools

Two real, well-known, non-controversial companies with genuinely different
risk/growth profiles, so the two memos read differently without inventing
anything negative about either company:

- **Costco (COST)** — stable, wide-moat, low-volatility blue chip.
- **NVIDIA (NVDA)** — high-growth, richly-valued, higher-volatility profile.

Static local snapshots only, fetched/authored once ahead of time and
committed as data files — no live network calls during the demo run:

```
data/snapshots/<ticker>/
  filing_10k.md      # paraphrased summary of business/risk factors/MD&A
                      # (not verbatim copyrighted filing text)
  news.md             # a handful of paraphrased recent headline summaries
  financials.json      # real reported figures: revenue, margins, growth, debt
                        # (facts aren't copyrightable — used directly)
```

Tools (plain Python functions wrapped as LangChain tools, same pattern as
the fraud demo's `tools/llm_tools.py`):

- `read_filing(ticker)` → returns `filing_10k.md` content
- `read_news(ticker)` → returns `news.md` content
- `read_financials(ticker)` → returns `financials.json` content
- `compute_ratios(financials)` → computes margin/growth/leverage ratios in
  Python, returns structured values (keeps arithmetic off the LLM)

## Demo harness

- Scaffolded as a standard LangGraph project (`langgraph.json` pointing at
  the deep agent graph) so `langgraph dev` opens **LangGraph Studio** —
  driven the same way as the fraud demo: submit a ticker, watch the lead
  agent's todo list populate, watch three parallel `task` calls fan out to
  subagents, watch files appear in the virtual filesystem, watch it pause
  at the interrupt before finalizing the memo, approve, watch it finish.
- A companion CLI script (`run.py <ticker>`) as a terminal-only fallback
  walkthrough if Studio isn't available live — prints the plan, subagent
  delegations, and final memo, and prompts `[a]pprove`/`[e]dit` at the
  interrupt point.
- Demo script: submit `COST`, walk the plan/fan-out/interrupt/approve flow
  end to end; submit `NVDA`, same flow, compare how the two memos differ
  given the different underlying financial/risk profiles.

## Error handling

- Missing/unrecognized ticker → tool returns a clear "no snapshot for
  ticker X, available: COST, NVDA" error string back to the agent rather
  than raising, so the agent can report it gracefully instead of crashing
  the run.
- Interrupt rejection ("edit" at the CLI prompt) → run pauses again after
  the lead incorporates feedback, same as approve/edit loop in the fraud
  demo's human review.

## Project structure

```
Fin-DA/
  README.md
  pyproject.toml / requirements.txt   # deepagents, langgraph, langchain-openai, python-dotenv
  .env.example                        # OPENAI_API_KEY
  langgraph.json
  agent.py                            # create_deep_agent(...) + SubAgent configs, interrupt_on
  tools.py                            # read_filing/read_news/read_financials/compute_ratios
  run.py                              # CLI harness fallback
  data/
    snapshots/
      COST/filing_10k.md, news.md, financials.json
      NVDA/filing_10k.md, news.md, financials.json
  docs/superpowers/specs/
    2026-07-11-analyst-desk-deepagents-design.md   # this file
```

## Testing

- Unit tests for `compute_ratios` (pure function, deterministic inputs).
- Unit tests for `read_filing`/`read_news`/`read_financials` snapshot
  loading, including the missing-ticker error path.
- One integration smoke test per ticker: run the full graph with the
  interrupt auto-approved, assert a memo file is produced and contains the
  disclaimer footer.
