# Analyst Desk (deepagents Fintech Demo) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a `deepagents`-based multi-agent demo that turns a stock ticker into a short investment memo, showcasing planning (`write_todos`), subagent delegation (`task`), the virtual filesystem, and a human-approval interrupt before the memo is finalized.

**Architecture:** A single `create_deep_agent()` lead agent delegates to three `SubAgent`-configured specialists (filings, news, financials) that each read local static snapshot data and report findings. The lead synthesizes a memo and calls a dedicated `publish_memo` tool, which is gated by `interrupt_on` for human approval. Runnable via LangGraph Studio (`langgraph dev`) or a CLI fallback (`run.py`).

**Tech Stack:** Python 3.11+, `deepagents`, `langgraph`, `langchain-openai` (model: `openai:gpt-4o-mini`), `pytest`.

## Global Constraints

- Python >=3.11 (deepagents requirement).
- No live network calls during demo runs — all filings/news/financials data comes from local files under `data/snapshots/`.
- Every generated memo must end with exactly this line: `Demo output for illustration only — not investment advice.`
- Only `COST` and `NVDA` are supported tickers. An unrecognized ticker must produce a graceful in-band string response from the relevant tool (e.g. `No snapshot for ticker 'X'. Available tickers: COST, NVDA`), never an unhandled exception.
- Tests that call the real OpenAI model must skip cleanly (not fail) when `OPENAI_API_KEY` is unset — unit tests for pure data/logic functions must never require an API key.

---

## Resolved API detail (confirmed against installed `deepagents==0.6.12` source)

Subagents do **not** automatically get `read_file`/`write_file`: `deepagents/middleware/subagents.py`'s `create_sub_agent()` builds each subagent's tool/middleware list purely from its own `SubAgent` spec (`spec["tools"]`, `spec.get("middleware", [])`) — there is no injected `FilesystemMiddleware` for subagents. The **lead** agent, by contrast, unconditionally gets one: `create_deep_agent()` in `deepagents/graph.py` always appends `FilesystemMiddleware(backend=backend, ...)` to the main agent's middleware stack, which adds `read_file`/`write_file`/`ls`/`grep`/`glob` (confirmed in `deepagents/middleware/filesystem.py`; `write_file` takes `file_path` and `content`).

Given this, the virtual-filesystem showcase lives on the **lead agent**, not the subagents: each specialist subagent reports its finding as the plain text it returns from `task()` (guaranteed delivery per `deepagents`' subagent contract); the lead then writes each finding to `/findings/*.md` and reads them back with its own `read_file`/`write_file` before synthesizing the memo — see the updated `LEAD_SYSTEM_PROMPT` in Task 3.

---

### Task 1: Project scaffolding

**Files:**
- Create: `requirements.txt`
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `tests/test_setup.py`

**Interfaces:**
- Consumes: nothing (first task).
- Produces: an installed environment (`deepagents`, `langgraph`, `langchain-openai`, `python-dotenv`, `pytest` importable) and a working `pytest` invocation, both required by every later task.

- [ ] **Step 1: Write `requirements.txt`**

```
deepagents>=0.6.0
langgraph>=0.2.60
langchain-openai>=0.2.0
python-dotenv>=1.0.0
pytest>=8.0.0
```

- [ ] **Step 2: Write `pyproject.toml`**

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
```

- [ ] **Step 3: Write `.env.example`**

```
OPENAI_API_KEY=sk-...
```

- [ ] **Step 4: Write `.gitignore`**

```
.venv/
__pycache__/
*.pyc
.env
workspace/
memo/
```

- [ ] **Step 5: Write `tests/test_setup.py`**

```python
def test_pytest_is_configured():
    assert True
```

- [ ] **Step 6: Create and activate a virtualenv, install dependencies**

Run: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
Expected: install completes with no errors.

- [ ] **Step 7: Run the test suite**

Run: `pytest -v`
Expected: `tests/test_setup.py::test_pytest_is_configured PASSED`, 1 passed.

- [ ] **Step 8: Commit**

```bash
git add requirements.txt pyproject.toml .env.example .gitignore tests/test_setup.py
git commit -m "chore: scaffold Analyst Desk project"
```

---

### Task 2: Snapshot data & tools module

**Files:**
- Create: `data/snapshots/COST/filing_10k.md`
- Create: `data/snapshots/COST/news.md`
- Create: `data/snapshots/COST/financials.json`
- Create: `data/snapshots/NVDA/filing_10k.md`
- Create: `data/snapshots/NVDA/news.md`
- Create: `data/snapshots/NVDA/financials.json`
- Create: `tools.py`
- Test: `tests/test_tools.py`

**Interfaces:**
- Consumes: nothing beyond Task 1's environment.
- Produces (used by Task 3's `agent.py`):
  - `read_filing(ticker: str) -> str`
  - `read_news(ticker: str) -> str`
  - `read_financials(ticker: str) -> str`
  - `compute_ratios(financials_json: str) -> str`
  - `publish_memo(ticker: str, memo_markdown: str) -> str`

- [ ] **Step 1: Create the COST snapshot files**

`data/snapshots/COST/filing_10k.md`:

```markdown
# Costco Wholesale Corporation (COST) — 10-K Summary (illustrative, FY2024)

*Approximate, paraphrased summary for demo purposes only. Based on
publicly available FY2024 (fiscal year ended September 2024) filings.
Figures are rounded and not guaranteed precise — do not use for real
financial decisions.*

## Business Description

Costco operates a global chain of membership-only warehouse clubs selling
a curated selection of food, general merchandise, and ancillary services
(pharmacy, optical, gas stations, travel) at high volume and low margin.
Revenue comes from two sources: merchandise sales and, more profitably,
annual membership fees. Costco relies on high inventory turnover, bulk
purchasing power, and a lean private-label ("Kirkland Signature") strategy
to keep prices low and drive repeat membership renewals.

## Risk Factors (top 3)

1. **Membership renewal dependence** — a large share of operating income
   comes from membership fees; a drop in renewal rates would hit profits
   disproportionately relative to revenue.
2. **Thin merchandise margins** — the low-margin model leaves little room
   to absorb cost inflation, tariffs, or supply chain disruption without
   raising prices and risking member attrition.
3. **Labor cost and unionization exposure** — a large hourly workforce
   means wage increases and labor relations directly affect margins.

## MD&A Highlights

Management highlighted continued steady comparable-sales growth, resilient
membership renewal rates in the high-80s to low-90s percent range, and
ongoing expansion of warehouse count internationally. E-commerce remains a
small but growing share of sales. Management characterized the business as
defensive relative to general retail given its value proposition in
inflationary environments.
```

`data/snapshots/COST/news.md`:

```markdown
# Recent News & Sentiment — COST (illustrative)

*Paraphrased summary of general recent narrative for demo purposes.*

- Coverage has generally been positive, framing Costco as a defensive,
  reliable performer even in a mixed consumer-spending environment.
- Analysts have repeatedly noted resilient membership renewal rates and
  steady traffic/comparable-sales growth as the key metrics to watch each
  quarter.
- Some commentary has flagged the stock's premium valuation relative to
  other retailers, arguing it prices in continued flawless execution.
- Recurring storylines: modest membership fee increases, continued
  international warehouse expansion, and steady (if unexciting)
  e-commerce growth.

**Overall sentiment: stable to positive**, with valuation cited as the
main point of caution rather than the underlying business.
```

`data/snapshots/COST/financials.json`:

```json
{
  "ticker": "COST",
  "fiscal_year": "FY2024 (ended Sept 2024)",
  "note": "Approximate, illustrative figures based on public filings, rounded for demo purposes. Do not use for real financial decisions.",
  "revenue_usd_millions": 254453,
  "prior_year_revenue_usd_millions": 242290,
  "net_income_usd_millions": 7367,
  "total_debt_usd_millions": 5377,
  "total_equity_usd_millions": 24646
}
```

- [ ] **Step 2: Create the NVDA snapshot files**

`data/snapshots/NVDA/filing_10k.md`:

```markdown
# NVIDIA Corporation (NVDA) — 10-K Summary (illustrative, FY2025)

*Approximate, paraphrased summary for demo purposes only. Based on
publicly available FY2025 (fiscal year ended January 2025) filings.
Figures are rounded and not guaranteed precise — do not use for real
financial decisions.*

## Business Description

NVIDIA designs GPUs and full-stack computing platforms, with its Data
Center segment (AI training and inference accelerators, networking, and
software) now dominating revenue, alongside smaller Gaming, Professional
Visualization, and Automotive segments. Growth has been driven by
hyperscaler and enterprise demand for AI infrastructure built on NVIDIA's
GPU architecture and CUDA software ecosystem.

## Risk Factors (top 3)

1. **Customer concentration** — a small number of large cloud/hyperscaler
   customers account for a substantial share of Data Center revenue; a
   pullback in their capital spending would materially affect results.
2. **Export controls and geopolitical risk** — restrictions on advanced
   chip sales to certain countries (notably China) have already reduced
   addressable revenue and could tighten further.
3. **Competitive and product-cycle risk** — competitors and hyperscalers'
   in-house custom silicon threaten NVIDIA's share over time, and rapid
   architecture cycles (e.g. Blackwell) require sustained execution.

## MD&A Highlights

Management attributed the year's very rapid revenue growth almost entirely
to Data Center demand for AI accelerators, with gross margins remaining
high but under some pressure from new product ramp costs. Management
flagged that sustaining growth rates at this scale gets structurally
harder as the revenue base grows, and that the stock's valuation prices in
continued strong execution.
```

`data/snapshots/NVDA/news.md`:

```markdown
# Recent News & Sentiment — NVDA (illustrative)

*Paraphrased summary of general recent narrative for demo purposes.*

- Coverage has centered heavily on AI infrastructure demand, with
  NVIDIA's Data Center results treated as a bellwether for the broader AI
  investment cycle.
- Recurring bullish themes: strong demand for successive GPU architecture
  generations, deep software/ecosystem moat (CUDA), and expansion into
  networking and full-stack systems.
- Recurring bearish/cautionary themes: stretched valuation, customer
  concentration among a handful of hyperscalers, competitive threats from
  custom silicon, and export-control headwinds affecting China revenue.
- Sentiment has been volatile around earnings dates and any news touching
  export policy or hyperscaler capital-spending plans.

**Overall sentiment: bullish on fundamentals, but higher-variance and
more headline-sensitive** than a typical blue-chip name.
```

`data/snapshots/NVDA/financials.json`:

```json
{
  "ticker": "NVDA",
  "fiscal_year": "FY2025 (ended Jan 2025)",
  "note": "Approximate, illustrative figures based on public filings, rounded for demo purposes. Do not use for real financial decisions.",
  "revenue_usd_millions": 130497,
  "prior_year_revenue_usd_millions": 60922,
  "net_income_usd_millions": 72880,
  "total_debt_usd_millions": 8463,
  "total_equity_usd_millions": 79327
}
```

- [ ] **Step 3: Write the failing tests**

`tests/test_tools.py`:

```python
import json

from tools import (
    compute_ratios,
    publish_memo,
    read_financials,
    read_filing,
    read_news,
)


def test_read_filing_returns_snapshot_for_known_ticker():
    result = read_filing("COST")
    assert "Costco" in result


def test_read_filing_returns_error_for_unknown_ticker():
    result = read_filing("ZZZZ")
    assert "No snapshot for ticker 'ZZZZ'" in result
    assert "COST" in result
    assert "NVDA" in result


def test_read_news_returns_snapshot_for_known_ticker():
    result = read_news("NVDA")
    assert "AI" in result


def test_read_news_returns_error_for_unknown_ticker():
    result = read_news("ZZZZ")
    assert "No snapshot for ticker 'ZZZZ'" in result


def test_read_financials_returns_valid_json_for_known_ticker():
    result = read_financials("COST")
    data = json.loads(result)
    assert data["revenue_usd_millions"] == 254453


def test_read_financials_returns_error_for_unknown_ticker():
    result = read_financials("ZZZZ")
    assert "No snapshot for ticker 'ZZZZ'" in result


def test_compute_ratios_computes_expected_values():
    financials = json.dumps(
        {
            "revenue_usd_millions": 110,
            "prior_year_revenue_usd_millions": 100,
            "net_income_usd_millions": 11,
            "total_debt_usd_millions": 20,
            "total_equity_usd_millions": 40,
        }
    )

    result = json.loads(compute_ratios(financials))

    assert result["revenue_growth_pct"] == 10.0
    assert result["net_margin_pct"] == 10.0
    assert result["debt_to_equity"] == 0.5


def test_publish_memo_writes_file_and_returns_confirmation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    result = publish_memo("cost", "# Memo\n\nDemo output for illustration only — not investment advice.")

    memo_path = tmp_path / "memo" / "COST.md"
    assert memo_path.exists()
    assert "Demo output for illustration only" in memo_path.read_text()
    assert "COST.md" in result
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `pytest tests/test_tools.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'tools'`.

- [ ] **Step 5: Implement `tools.py`**

```python
import json
from pathlib import Path

SNAPSHOT_DIR = Path(__file__).parent / "data" / "snapshots"
AVAILABLE_TICKERS = ["COST", "NVDA"]


def _snapshot_path(ticker: str, filename: str) -> Path:
    return SNAPSHOT_DIR / ticker.upper() / filename


def _missing_ticker_message(ticker: str) -> str:
    available = ", ".join(AVAILABLE_TICKERS)
    return f"No snapshot for ticker '{ticker}'. Available tickers: {available}"


def read_filing(ticker: str) -> str:
    """Read the summarized 10-K filing for a ticker."""
    path = _snapshot_path(ticker, "filing_10k.md")
    if not path.exists():
        return _missing_ticker_message(ticker)
    return path.read_text()


def read_news(ticker: str) -> str:
    """Read recent news and sentiment summaries for a ticker."""
    path = _snapshot_path(ticker, "news.md")
    if not path.exists():
        return _missing_ticker_message(ticker)
    return path.read_text()


def read_financials(ticker: str) -> str:
    """Read raw reported financial figures (as a JSON string) for a ticker."""
    path = _snapshot_path(ticker, "financials.json")
    if not path.exists():
        return _missing_ticker_message(ticker)
    return path.read_text()


def compute_ratios(financials_json: str) -> str:
    """Compute revenue growth, net margin, and debt-to-equity from a financials JSON string."""
    data = json.loads(financials_json)
    revenue = data["revenue_usd_millions"]
    prior_revenue = data["prior_year_revenue_usd_millions"]
    net_income = data["net_income_usd_millions"]
    total_debt = data["total_debt_usd_millions"]
    total_equity = data["total_equity_usd_millions"]

    ratios = {
        "revenue_growth_pct": round((revenue - prior_revenue) / prior_revenue * 100, 2),
        "net_margin_pct": round(net_income / revenue * 100, 2),
        "debt_to_equity": round(total_debt / total_equity, 2),
    }
    return json.dumps(ratios, indent=2)


def publish_memo(ticker: str, memo_markdown: str) -> str:
    """Write the finalized investment memo for a ticker to memo/<TICKER>.md."""
    ticker = ticker.upper()
    memo_dir = Path("memo")
    memo_dir.mkdir(exist_ok=True)
    memo_path = memo_dir / f"{ticker}.md"
    memo_path.write_text(memo_markdown)
    return f"Memo published to {memo_path}"
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `pytest tests/test_tools.py -v`
Expected: 7 passed.

- [ ] **Step 7: Commit**

```bash
git add data/snapshots tools.py tests/test_tools.py
git commit -m "feat: add snapshot data and tools module"
```

---

### Task 3: Lead agent + subagents + LangGraph Studio wiring

**Files:**
- Create: `agent.py`
- Create: `langgraph.json`
- Test: `tests/test_agent_smoke.py`

**Interfaces:**
- Consumes: `read_filing`, `read_news`, `read_financials`, `compute_ratios`, `publish_memo` from `tools.py` (Task 2).
- Produces (used by Task 4's `run.py` and by `langgraph.json`):
  - `build_agent(checkpointer=None) -> CompiledStateGraph` — pass a `langgraph.checkpoint.memory.MemorySaver()` (or any checkpointer) to control state persistence; defaults to a fresh `MemorySaver()`.
  - `agent` — module-level compiled graph instance (`build_agent()`), the entry point LangGraph Studio loads.

- [ ] **Step 1: Write the failing smoke test**

`tests/test_agent_smoke.py`:

```python
import os

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

pytestmark = pytest.mark.skipif(
    not os.environ.get("OPENAI_API_KEY"),
    reason="requires OPENAI_API_KEY for a real LLM call",
)


@pytest.mark.parametrize("ticker", ["COST", "NVDA"])
def test_full_run_produces_approved_memo(tmp_path, monkeypatch, ticker):
    # Imported here, not at module level: importing `agent` constructs the
    # OpenAI client immediately, which would blow up at collection time
    # (before skipif can apply) when OPENAI_API_KEY is unset.
    from agent import build_agent

    monkeypatch.chdir(tmp_path)
    agent = build_agent(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": f"test-{ticker}"}}

    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": f"Research {ticker} and write an investment memo.",
                }
            ]
        },
        config=config,
        version="v2",
    )

    while result.interrupts:
        result = agent.invoke(
            Command(resume={"decisions": [{"type": "approve"}]}),
            config=config,
            version="v2",
        )

    memo_path = tmp_path / "memo" / f"{ticker}.md"
    assert memo_path.exists()
    content = memo_path.read_text()
    assert "Demo output for illustration only — not investment advice." in content
```

- [ ] **Step 2: Run test to verify it fails or skips**

Run: `pytest tests/test_agent_smoke.py -v`
Expected: if `OPENAI_API_KEY` is unset, `2 skipped`. If it is set, `FAIL` with `ModuleNotFoundError: No module named 'agent'`. Either outcome is expected at this point — the point is it must not pass yet.

- [ ] **Step 3: Implement `agent.py`**

```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langgraph.checkpoint.memory import MemorySaver

from tools import compute_ratios, publish_memo, read_filing, read_financials, read_news

WORKSPACE_ROOT = "workspace"

FILINGS_ANALYST = {
    "name": "filings-analyst",
    "description": (
        "Reads a company's 10-K filing snapshot and extracts business description, "
        "risk factors, and MD&A highlights."
    ),
    "system_prompt": (
        "You are a filings analyst. Call read_filing with the ticker you were given. "
        "Summarize the business description, the top 3 risk factors, and MD&A "
        "highlights in under 200 words. Your final reply must be that summary, since "
        "that is what gets returned to the lead analyst."
    ),
    "tools": [read_filing],
}

NEWS_ANALYST = {
    "name": "news-analyst",
    "description": "Reads a company's recent news/sentiment snapshot and summarizes the narrative.",
    "system_prompt": (
        "You are a news and sentiment analyst. Call read_news with the ticker you were "
        "given. Summarize the recent narrative and overall sentiment in under 150 words. "
        "Your final reply must be that summary, since that is what gets returned to the "
        "lead analyst."
    ),
    "tools": [read_news],
}

FINANCIALS_ANALYST = {
    "name": "financials-analyst",
    "description": "Reads a company's financial snapshot, computes ratios, and summarizes financial health.",
    "system_prompt": (
        "You are a financials analyst. Call read_financials with the ticker you were "
        "given, then call compute_ratios on the returned JSON string. Summarize revenue "
        "growth, net margin, and debt-to-equity in under 150 words. Your final reply "
        "must be that summary, since that is what gets returned to the lead analyst."
    ),
    "tools": [read_financials, compute_ratios],
}

LEAD_SYSTEM_PROMPT = """You are the lead analyst at Analyst Desk, a research desk that turns a \
stock ticker into a short investment memo.

For each request:
1. Use write_todos to plan: delegate to filings-analyst, news-analyst, and \
   financials-analyst, write each finding to disk, then synthesize a memo.
2. Delegate to all three subagents using the task tool, passing the ticker in each \
   task. Each subagent's reply IS its finding.
3. Write each finding to the filesystem for the record, using write_file: the \
   filings-analyst finding to /findings/filings.md, the news-analyst finding to \
   /findings/news.md, and the financials-analyst finding to /findings/financials.md.
4. Read all three files back with read_file, then synthesize a memo in markdown with \
   sections: Summary, Business Overview, Financial Health, Recent News, Risks, and a \
   one-line stance. This is a research summary, not a buy/sell recommendation.
5. End the memo with exactly this line on its own: \
   "Demo output for illustration only — not investment advice."
6. Call publish_memo with the ticker and the full memo markdown text to finalize it.
"""


def build_agent(checkpointer=None):
    return create_deep_agent(
        model="openai:gpt-4o-mini",
        system_prompt=LEAD_SYSTEM_PROMPT,
        subagents=[FILINGS_ANALYST, NEWS_ANALYST, FINANCIALS_ANALYST],
        tools=[publish_memo],
        backend=FilesystemBackend(root_dir=WORKSPACE_ROOT, virtual_mode=True),
        interrupt_on={"publish_memo": True},
        checkpointer=checkpointer or MemorySaver(),
    )


agent = build_agent()
```

- [ ] **Step 4: Write `langgraph.json`**

```json
{
  "dependencies": ["."],
  "graphs": {
    "analyst_desk": "./agent.py:agent"
  },
  "env": ".env"
}
```

- [ ] **Step 5: Run test to verify it passes (requires a real `OPENAI_API_KEY`)**

Run: `OPENAI_API_KEY=sk-... pytest tests/test_agent_smoke.py -v`
Expected: `2 passed`. This makes real (cheap, `gpt-4o-mini`) API calls — expect on the order of a few cents total, not free. The test only asserts on the final memo, not on `/findings/*.md`.

- [ ] **Step 6: Commit**

```bash
git add agent.py langgraph.json tests/test_agent_smoke.py
git commit -m "feat: add lead agent, subagents, and Studio wiring"
```

---

### Task 4: CLI harness

**Files:**
- Create: `run.py`

**Interfaces:**
- Consumes: `build_agent` from `agent.py` (Task 3); `Command` from `langgraph.types`; `MemorySaver` from `langgraph.checkpoint.memory`.
- Produces: a `main(argv=None)` entry point runnable as `python run.py <ticker> [--auto-approve]`.

- [ ] **Step 1: Write `run.py`**

```python
import argparse

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from agent import build_agent


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the Analyst Desk deep agent for a ticker.")
    parser.add_argument("ticker", help="Ticker to research, e.g. COST or NVDA")
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Skip the interactive approval prompt (for scripted/CI runs)",
    )
    args = parser.parse_args(argv)

    agent = build_agent(checkpointer=MemorySaver())
    config = {"configurable": {"thread_id": f"analyst-desk-{args.ticker.upper()}"}}

    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": f"Research {args.ticker.upper()} and write an investment memo.",
                }
            ]
        },
        config=config,
        version="v2",
    )

    while result.interrupts:
        action_request = result.interrupts[0].value["action_requests"][0]
        print(f"\n--- Approval requested: {action_request['name']} ---")
        print(f"Args: {action_request['args']}\n")

        if args.auto_approve:
            decision = {"type": "approve"}
        else:
            choice = input("[a]pprove / [r]eject (with feedback)? ").strip().lower()
            if choice == "r":
                reason = input("Feedback: ")
                decision = {"type": "reject", "message": reason}
            else:
                decision = {"type": "approve"}

        result = agent.invoke(
            Command(resume={"decisions": [decision]}),
            config=config,
            version="v2",
        )

    final_message = result.value["messages"][-1].content
    print("\n--- Final response ---")
    print(final_message)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Manually verify the CLI end to end**

Run: `OPENAI_API_KEY=sk-... python run.py COST --auto-approve`
Expected: prints `--- Approval requested: publish_memo ---` with the memo args, then `--- Final response ---` followed by text that includes `Demo output for illustration only — not investment advice.`; exits 0. Confirm `memo/COST.md` now exists with the same content.

- [ ] **Step 3: Commit**

```bash
git add run.py
git commit -m "feat: add CLI harness for scripted/live demo runs"
```

---

### Task 5: README and demo script

**Files:**
- Create: `README.md`

**Interfaces:**
- Consumes: nothing new (documents Tasks 1–4).
- Produces: nothing consumed by other tasks — this is the last task.

- [ ] **Step 1: Write `README.md`**

```markdown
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
                    lead synthesizes memo from
                    each subagent's task() reply
                                ▼
                    interrupt_on publish_memo
                    (human approves/rejects in CLI/Studio)
                                ▼
                    memo/<TICKER>.md written, run ends
```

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
```

- [ ] **Step 2: Manually verify `langgraph dev` starts cleanly**

Run: `langgraph dev` in a terminal (with `OPENAI_API_KEY` set in `.env`)
Expected: prints a local Studio URL with no tracebacks. Ctrl-C to stop.

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: add README with setup and demo script"
```
