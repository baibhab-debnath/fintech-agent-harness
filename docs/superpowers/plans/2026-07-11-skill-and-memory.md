# Analyst Desk — Skill + Memory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `deepagents` Skill (memo house style) and persistent Memory (`AGENTS.md`) to the existing Analyst Desk lead agent, routed via `CompositeBackend` to tracked repo directories.

**Architecture:** `agent.py`'s single `FilesystemBackend` becomes a `CompositeBackend` with three routes — `/findings/` stays on the existing ephemeral `workspace/` backend, `/skills/` and `/memory/` each get their own `FilesystemBackend` rooted directly at the tracked `skills/` and `memory/` directories (route prefixes are stripped before resolving against a routed backend's `root_dir` — confirmed against installed source). `create_deep_agent` gets `skills=["/skills/"]`, `memory=["/memory/AGENTS.md"]`, and a `permissions` entry denying writes to `/skills/**`.

**Tech Stack:** Same as the existing project — Python 3.11+, `deepagents==0.6.12`, `langgraph`, `pytest`. No new dependencies.

## Global Constraints

- `skills=[...]` entries must be container directories holding skill subdirectories (`source/skill-name/SKILL.md`), never a single skill's own directory — confirmed against `deepagents/middleware/skills.py`.
- `CompositeBackend` strips the matched route prefix before resolving against that route's backend `root_dir` — confirmed against `deepagents/backends/composite.py` (`CompositeBackend._get_backend_and_key`). Each tracked directory needs its own backend instance rooted directly at that directory.
- The `SKILL.md` `name:` frontmatter field must exactly match its parent directory name (`memo-house-style`).
- `skills/` and `memory/` are tracked in git (not gitignored) — `workspace/` and `memo/` remain gitignored, unchanged.
- The seeded `memory/AGENTS.md` must still be present (additive, not replaced) after any test or demo run that triggers a memory update.
- Tests that call the real OpenAI model must skip cleanly when `OPENAI_API_KEY` is unset, matching the existing `test_agent_smoke.py` pattern.

---

### Task 1: Skill and memory files

**Files:**
- Create: `skills/memo-house-style/SKILL.md`
- Create: `memory/AGENTS.md`
- Test: `tests/test_skill_and_memory_files.py`

**Interfaces:**
- Consumes: nothing.
- Produces: two tracked files on disk that Task 2's `agent.py` changes will reference by path (`skills/memo-house-style/SKILL.md`, `memory/AGENTS.md`). No Python interfaces — this task is pure content.

- [ ] **Step 1: Write the failing test**

`tests/test_skill_and_memory_files.py`:

```python
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent


def test_skill_file_exists_with_matching_frontmatter_name():
    skill_path = REPO_ROOT / "skills" / "memo-house-style" / "SKILL.md"
    content = skill_path.read_text()
    assert content.startswith("---\n")
    assert "name: memo-house-style" in content
    assert "description:" in content
    assert "Demo output for illustration only" in content


def test_memory_file_exists_with_seeded_preferences():
    memory_path = REPO_ROOT / "memory" / "AGENTS.md"
    content = memory_path.read_text()
    assert "Quantify risk in concrete terms" in content
    assert "Never use definitive buy/sell language" in content
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_skill_and_memory_files.py -v`
Expected: FAIL — `FileNotFoundError` for `skills/memo-house-style/SKILL.md`.

- [ ] **Step 3: Create `skills/memo-house-style/SKILL.md`**

```markdown
---
name: memo-house-style
description: House formatting and tone rules for Analyst Desk investment memos — required sections, disclaimer wording, and stance tone.
---

# Analyst Desk memo house style

Use this whenever you're drafting the final investment memo.

## Required sections, in order

1. **Summary** — two or three sentences.
2. **Business Overview** — what the company does.
3. **Financial Health** — revenue growth, net margin, debt-to-equity.
4. **Recent News** — narrative and sentiment.
5. **Risks** — the top risks, grounded in the filings finding.
6. **Stance** — one line. This is a research summary, not a
   recommendation — never use definitive buy/sell language.

## Disclaimer

End the memo with exactly this line, on its own:

```
Demo output for illustration only — not investment advice.
```

## Tone

Quantify risk in concrete terms where the underlying data supports it
(numbers, ranges) rather than relying only on adjectives like
"significant" or "notable".
```

- [ ] **Step 4: Create `memory/AGENTS.md`**

```markdown
# Analyst Desk house preferences

- Quantify risk in concrete terms (numbers, ranges), not just adjectives
  like "significant" or "notable".
- Never use definitive buy/sell language — this is a research summary,
  not a recommendation.
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_skill_and_memory_files.py -v`
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add skills/ memory/ tests/test_skill_and_memory_files.py
git commit -m "feat: add memo-house-style skill and seeded memory file"
```

---

### Task 2: Wire skill + memory + routed backend into the lead agent

**Files:**
- Modify: `agent.py`
- Modify: `.gitignore`
- Test: `tests/test_agent_smoke.py` (extend)

**Interfaces:**
- Consumes: `skills/memo-house-style/SKILL.md` and `memory/AGENTS.md` from Task 1 (referenced by path only, not imported).
- Produces: `build_agent(checkpointer=None)` keeps its exact existing signature and return type (`CompiledStateGraph`) — Task 2 changes its internals only. `run.py` and the existing `test_agent_smoke.py` tests require no changes to keep working.

- [ ] **Step 1: Confirm `.gitignore` doesn't already ignore the new tracked dirs**

Run: `grep -n "skills\|memory" /Users/suraj/Projects/Talks/Fin-DA/.gitignore`
Expected: no output (neither pattern present). If either is present, remove it — `skills/` and `memory/` must be tracked, unlike `workspace/` and `memo/`.

- [ ] **Step 2: Write the failing test — extend `tests/test_agent_smoke.py`**

Add this test to the existing file (keep the existing `test_full_run_produces_approved_memo` test as-is):

```python
def test_reject_with_feedback_persists_to_memory(tmp_path, monkeypatch):
    from agent import build_agent

    memory_path = Path(__file__).parent.parent / "memory" / "AGENTS.md"
    seeded_content = memory_path.read_text()
    monkeypatch.chdir(tmp_path)

    try:
        agent = build_agent(checkpointer=MemorySaver())
        config = {"configurable": {"thread_id": "test-memory-COST"}}

        result = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": "Research COST and write an investment memo.",
                    }
                ]
            },
            config=config,
            version="v2",
        )
        assert result.interrupts, "expected the publish_memo interrupt to fire"

        result = agent.invoke(
            Command(
                resume={
                    "decisions": [
                        {
                            "type": "reject",
                            "message": (
                                "Always mention regulatory risk explicitly in the "
                                "Risks section from now on."
                            ),
                        }
                    ]
                }
            ),
            config=config,
            version="v2",
        )
        while result.interrupts:
            result = agent.invoke(
                Command(resume={"decisions": [{"type": "approve"}]}),
                config=config,
                version="v2",
            )

        updated_content = memory_path.read_text()
        assert updated_content.startswith(seeded_content[:40])
        assert len(updated_content) > len(seeded_content)
    finally:
        memory_path.write_text(seeded_content)
```

Add the missing import at the top of the file (`Path` is not yet imported there):

```python
from pathlib import Path
```

- [ ] **Step 3: Run test to verify it fails or skips**

Run: `pytest tests/test_agent_smoke.py -v`
Expected: if `OPENAI_API_KEY` is unset, all tests `SKIPPED`. If set, the new test fails — `agent.py` doesn't pass `skills=`/`memory=` yet, so there's no memory file being written to at `memory/AGENTS.md` relative to `tmp_path` (the file read is the tracked repo one, which won't have changed). Either outcome is expected at this point.

- [ ] **Step 4: Modify `agent.py`**

Replace the import and backend lines. Note `REPO_ROOT` is new and is
reused below to anchor the skills/memory backends to an absolute path —
`monkeypatch.chdir(tmp_path)` in tests would otherwise make relative
`root_dir="skills"`/`"memory"` resolve under `tmp_path`, missing the real
tracked files entirely:

```python
from pathlib import Path

from dotenv import load_dotenv
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission

REPO_ROOT = Path(__file__).resolve().parent

load_dotenv(REPO_ROOT / ".env")

from tools import compute_ratios, publish_memo, read_filing, read_financials, read_news

WORKSPACE_ROOT = "workspace"
```

Replace the `LEAD_SYSTEM_PROMPT` definition:

```python
LEAD_SYSTEM_PROMPT = """You are the lead analyst at Analyst Desk, a research desk that turns a \
stock ticker into a short investment memo.

For each request:
1. Use write_todos to plan: delegate to filings-analyst, news-analyst, and \
   financials-analyst, write each finding to disk, read the memo-house-style skill, \
   then synthesize a memo.
2. Delegate to all three subagents using the task tool, passing the ticker in each \
   task. Each subagent's reply IS its finding.
3. Write each finding to the filesystem for the record, using write_file: the \
   filings-analyst finding to /findings/filings.md, the news-analyst finding to \
   /findings/news.md, and the financials-analyst finding to /findings/financials.md.
4. Read all three files back with read_file, then read the memo-house-style skill \
   and synthesize the memo accordingly.
5. Call publish_memo with the ticker and the full memo markdown text to finalize it.
"""
```

Replace `build_agent`:

```python
def build_agent(checkpointer=None):
    """Build the Analyst Desk graph.

    `checkpointer` defaults to `None` so the module-level `agent` below (the
    one LangGraph Studio loads via `langgraph.json`) gets platform-managed
    persistence — Studio's dev server rejects a graph with a checkpointer
    already attached. Standalone callers (the CLI, tests) should pass an
    explicit checkpointer, e.g. `langgraph.checkpoint.memory.MemorySaver()`.

    The backend is a `CompositeBackend`: `/findings/` stays on the ephemeral
    `workspace/` dir (gitignored, resolved relative to the current working
    directory so tests can isolate it via chdir); `/skills/` and `/memory/`
    are routed to their own `FilesystemBackend`s rooted at the tracked
    `skills/` and `memory/` repo directories via an absolute path, so they
    resolve to the real repo regardless of the caller's cwd. `CompositeBackend`
    strips the matched route prefix before resolving against the routed
    backend's `root_dir`, so each tracked directory needs its own backend
    instance rooted directly at that directory.
    """
    backend = CompositeBackend(
        default=FilesystemBackend(root_dir=WORKSPACE_ROOT, virtual_mode=True),
        routes={
            "/skills/": FilesystemBackend(root_dir=str(REPO_ROOT / "skills"), virtual_mode=True),
            "/memory/": FilesystemBackend(root_dir=str(REPO_ROOT / "memory"), virtual_mode=True),
        },
    )
    return create_deep_agent(
        model="openai:gpt-4o-mini",
        system_prompt=LEAD_SYSTEM_PROMPT,
        subagents=[FILINGS_ANALYST, NEWS_ANALYST, FINANCIALS_ANALYST],
        tools=[publish_memo],
        backend=backend,
        skills=["/skills/"],
        memory=["/memory/AGENTS.md"],
        permissions=[
            FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny"),
        ],
        interrupt_on={"publish_memo": True},
        checkpointer=checkpointer,
    )


agent = build_agent()
```

- [ ] **Step 5: Run the full test suite**

Run: `pytest -v`
Expected: with `OPENAI_API_KEY` unset, the two real-LLM test files (`test_agent_smoke.py`, both the original test and the new one) report `SKIPPED`; `test_skill_and_memory_files.py` and `test_tools.py` and `test_setup.py` all `PASSED`. With `OPENAI_API_KEY` set, everything `PASSED` — this makes real (cheap, `gpt-4o-mini`) API calls, expect on the order of a few cents.

- [ ] **Step 6: Structurally verify the graph still builds (no API key required beyond a dummy one)**

Run: `OPENAI_API_KEY=sk-test-dummy python3 -c "from agent import build_agent; a = build_agent(); print([n for n in a.get_graph().nodes][:10])"`
Expected: prints a list of node names including `'model'` and `'tools'`, no traceback. This confirms `CompositeBackend`/`skills=`/`memory=`/`permissions=` are wired without error, independent of whether a real model call succeeds.

- [ ] **Step 7: Commit**

```bash
git add agent.py .gitignore tests/test_agent_smoke.py
git commit -m "feat: wire memo-house-style skill and persistent memory into lead agent"
```

---

### Task 3: README demo script and reset note

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: nothing new.
- Produces: nothing consumed by other tasks — this is the last task.

- [ ] **Step 1: Extend the "Demo script" section**

In `README.md`, replace the existing "Demo script" section (currently numbered 1–4) with:

```markdown
## Demo script

1. Open Studio, walk through the graph: lead agent, `task` tool, three
   subagents, `publish_memo`.
2. Submit `COST` — watch the plan populate, the fan-out to all three
   subagents, then the pause at `publish_memo`. Approve it, watch the
   memo finish.
3. Submit `NVDA` — same flow, compare how the memo differs given NVDA's
   very different growth/valuation/risk profile versus COST.
4. Submit `COST` again. At the `publish_memo` pause, reject with
   feedback, e.g. "hedge the stance more." Watch the lead retry and
   re-request approval.
5. After approving, run `git diff memory/AGENTS.md` in a terminal next
   to Studio/CLI — show the new line the lead saved to memory on its
   own, with no extra prompt engineering.
6. Recap: `deepagents` gives you planning, delegation, a filesystem,
   skills, memory, and approval gates out of the box — the same
   primitives Fraud Guard wired by hand as explicit LangGraph nodes and
   an `interrupt_before`.

**Before the next take:** run `git checkout memory/AGENTS.md` to reset
memory to its seeded baseline — otherwise repeated demo runs compound
each other's learned preferences.
```

- [ ] **Step 2: Add a line to "Project structure"**

In `README.md`'s "Project structure" code block, add these two lines after the `data/snapshots/` block:

```
skills/memo-house-style/SKILL.md   # progressive-disclosure memo formatting rules
memory/AGENTS.md                   # persistent house preferences, editable by the agent
```

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: document skill/memory demo flow and reset-between-takes note"
```
