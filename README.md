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

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) — dependency management and the venv.
  Install with `curl -LsSf https://astral.sh/uv/install.sh | sh` or
  `brew install uv` if you don't already have it.
- An `OPENAI_API_KEY` (the lead and all three subagents run on
  `openai:gpt-4o-mini`) — get one at
  [platform.openai.com](https://platform.openai.com/api-keys).
- Optionally, a [LangSmith](https://smith.langchain.com) API key for
  tracing (see [Guardrails](#guardrails) below) — not required to run the
  demo.

## Setup

```bash
uv sync                # creates .venv and installs the locked dependencies
cp .env.example .env   # then fill in OPENAI_API_KEY
```

`uv sync` reads `pyproject.toml`/`uv.lock` and manages `.venv` for you —
no manual `pip install` step, and no separate `venv` creation. Re-run it
any time `pyproject.toml` changes.

## Run it

```bash
uv run python run.py COST
# or, to skip the interactive approve/reject prompt:
uv run python run.py NVDA --auto-approve
```

(`uv run` picks up `.venv` automatically — if you'd rather activate it
once per shell instead, `source .venv/bin/activate` and then plain
`python run.py ...` works identically.)

`run.py` calls the agent directly in-process — no server, no browser.
It renders the run live in the terminal via `rich`: a plan panel that
updates as todos complete, colored delegation lines as the lead fans
work out to the three subagents, file operations as they happen, and a
proper approval panel with the memo rendered as real markdown. Approve
or reject (with feedback) when prompted; on reject the lead revises and
asks again. A token/cost summary prints after every run.

CLI flags (`uv run python run.py --help` for the full list):

| Flag | Default | Purpose |
|---|---|---|
| `--auto-approve` | off | Skip the interactive approval prompt (for scripted/CI runs) |
| `--max-tokens` | 200,000 | Abort the run if cumulative token usage crosses this cap |
| `--require-approval` | `publish_memo,save_house_preference` | Comma-separated tool names to gate behind human approval |

## Guardrails

Things worth knowing about for anyone extending this past a demo:

- **Token budget** — `--max-tokens` (default 200,000) aborts the run the
  moment cumulative usage across the lead and all three subagents crosses
  the cap, instead of letting a stuck agent keep spending. `run.py` also
  sets a `recursion_limit` of 50 super-steps as a second, cheaper backstop
  against genuine infinite loops. Both are single-user, single-run knobs —
  this is a CLI demo, not a multi-tenant service, so "per request / per
  user / global" collapses to one. Both live in `guardrails.py`.
- **Human-in-the-loop approval** — `interrupt_on` gates two tools behind
  human review by default: `publish_memo` (the one irreversible action —
  finalizes the memo) and `save_house_preference` (the one tool whose
  effects outlast the current run, since it persists to
  `memory/AGENTS.md` and silently shapes every future run). Extend or
  narrow this with `--require-approval`; see `agent.py`'s
  `GATEABLE_TOOLS`/`DEFAULT_INTERRUPT_TOOLS` for the full list of tools
  that can be gated.
- **Tracing** — uncomment the `LANGCHAIN_TRACING_V2` block in `.env.example`
  and every run traces to [LangSmith](https://smith.langchain.com): full
  input/output at every step, across the lead and all three subagents, no
  code changes required.
- **Evals** — `tests/test_agent_smoke.py` runs real end-to-end research +
  memo cycles against `OPENAI_API_KEY` and checks the output, not just that
  it didn't crash: all six required sections present (`_assert_valid_memo`),
  the disclaimer line verbatim, no definitive buy/sell language anywhere in
  the memo (the one rule `skills/memo-house-style/SKILL.md` cares most
  about), and that the human-in-the-loop gates actually pause the run when
  configured to. Run with `uv run pytest` (needs `OPENAI_API_KEY` for the
  live-agent tests; those skip cleanly without it, the rest always run).
- **Capability scoping** — `FilesystemPermission` denies writes to
  `/skills/` and `/memory/`, and the agent's toolset is a fixed allowlist —
  there's no dynamic tool-loading for a "capability scoping" concern to
  apply to. Subagents are also already grounded in `data/snapshots/*`
  rather than parametric memory — they have no tool that lets them answer
  from anything else.

## Demo script

1. `uv run python run.py COST` — watch the plan panel populate, the
   fan-out to all three subagents render as colored delegation lines,
   then the pause at the memo approval panel showing the rendered memo.
   Approve it, watch it finish and write `memo/COST.md`.
2. `uv run python run.py NVDA` — same flow, compare how the memo differs
   given NVDA's very different growth/valuation/risk profile versus COST.
3. `uv run python run.py COST` again. At the approval prompt, reject with
   feedback, e.g. "hedge the stance more." Watch the lead revise and
   re-request approval.
4. After approving, run `git diff memory/AGENTS.md` in another
   terminal — show the new line the lead saved via
   `save_house_preference`, a dedicated append-only tool (a live test run
   showed that asking the model to hand-edit the file via the generic
   `edit_file` tool was unreliable — sometimes a no-op, once outright
   corrupted the file).
5. Recap: `deepagents` gives you planning, delegation, a filesystem,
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
                    interrupt_on publish_memo, save_house_preference
                    (human approves/rejects in the CLI)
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

**A more detailed, diagram-heavy view** — execution flow, component
architecture, and every branch (approve/reject, token budget,
recursion limit) — lives in `docs/architecture.html`. It's a
self-contained page with no server or internet dependency; open it with
`open docs/architecture.html`.

**The literal compiled LangGraph** — the framework's own internal
node/middleware pipeline, not the conceptual diagrams above — via
`uv run python graph.py`. Prints Mermaid text (no image, no server, no
`langgraph dev`, no LangSmith account); paste it into a fenced
` ```mermaid ` block (GitHub renders it natively) or
[mermaid.live](https://mermaid.live) for an image. Building the agent
only constructs the graph, so this doesn't need a real `OPENAI_API_KEY`.
(`langgraph dev`/Studio was deliberately dropped from this repo earlier —
its single-worker dev server hit reproducible deadlocks on this exact
workload — so this is the supported way to see the graph, not that.)

### Module layout

The code is split by concern rather than kept in one script, so each file
has a single reason to change:

- **`agent.py`** — `build_agent()`: wires up `create_deep_agent(...)`, the
  three subagent configs, the lead's system prompt, and `interrupt_on`.
  The only file that knows how the graph itself is assembled.
- **`tools.py`** — the six functions the agent actually calls
  (`read_filing`, `read_news`, `read_financials`, `compute_ratios`,
  `publish_memo`, `save_house_preference`). Nothing else.
- **`paths.py`** — where the demo's static data and persistent memory
  file live on disk, and how a ticker resolves to a snapshot path.
  Used by `tools.py` and `agent.py`.
- **`guardrails.py`** — the caps and cost accounting that bound one CLI
  run: `TokenBudgetExceeded`, the pricing table, `DEFAULT_MAX_TOKENS`,
  `RECURSION_LIMIT`. No UI or LangChain-callback dependency — pure
  accounting logic.
- **`progress.py`** — `DemoCallbackHandler`, a LangChain callback handler
  that renders live progress (delegation, file ops, the plan panel) as
  it fires automatically during `agent.invoke()`.
- **`approval.py`** — the human-in-the-loop approval flow: rendering an
  interrupted tool call for review and collecting the reviewer's
  decision. Only invoked explicitly from `run.py`'s interrupt loop,
  unlike `progress.py`'s automatic callbacks.
- **`run.py`** — the CLI entrypoint. Just `argparse` and `main()`'s
  orchestration, importing everything above.
- **`graph.py`** — prints the compiled graph as Mermaid text. The one
  file that doesn't import `run.py`/`progress.py`/`approval.py` at all;
  it only needs `agent.py`.

## Project structure

```
pyproject.toml / uv.lock            # deps (uv-managed), pytest config
.env.example                        # OPENAI_API_KEY, optional LangSmith vars
agent.py                            # create_deep_agent(...), subagent configs, interrupt_on
tools.py                            # read_filing/read_news/read_financials/compute_ratios/publish_memo/save_house_preference
paths.py                            # data/memory file locations, ticker resolution
guardrails.py                       # token budget, recursion limit, pricing table
progress.py                         # rich rendering: live tool/LLM call progress (automatic callback)
approval.py                         # rich rendering: human-in-the-loop approval prompts (explicit call)
run.py                              # CLI entrypoint (argparse + orchestration), the only way to run the demo
graph.py                            # prints the compiled graph as Mermaid text, no server needed
data/snapshots/                     # real, sourced data (Costco FY2025 10-K, NVIDIA FY2026 10-K, current news)
  COST/filing_10k.md, news.md, financials.json
  NVDA/filing_10k.md, news.md, financials.json
skills/memo-house-style/SKILL.md    # progressive-disclosure memo formatting rules
memory/AGENTS.md                    # persistent house preferences, editable by the agent
tests/                              # pytest suite — structural tests + live-agent evals
docs/architecture.html              # detailed diagrams: execution flow, components, branching/guardrails
docs/superpowers/specs/
  2026-07-11-analyst-desk-deepagents-design.md
docs/superpowers/plans/
  2026-07-11-analyst-desk-deepagents.md
```
