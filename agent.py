from pathlib import Path

from dotenv import load_dotenv
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission

REPO_ROOT = Path(__file__).resolve().parent

load_dotenv(REPO_ROOT / ".env")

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
