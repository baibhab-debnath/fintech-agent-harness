from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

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
    """Build the Analyst Desk graph.

    `checkpointer` defaults to `None` so the module-level `agent` below (the
    one LangGraph Studio loads via `langgraph.json`) gets platform-managed
    persistence — Studio's dev server rejects a graph with a checkpointer
    already attached. Standalone callers (the CLI, tests) should pass an
    explicit checkpointer, e.g. `langgraph.checkpoint.memory.MemorySaver()`.
    """
    return create_deep_agent(
        model="openai:gpt-4o-mini",
        system_prompt=LEAD_SYSTEM_PROMPT,
        subagents=[FILINGS_ANALYST, NEWS_ANALYST, FINANCIALS_ANALYST],
        tools=[publish_memo],
        backend=FilesystemBackend(root_dir=WORKSPACE_ROOT, virtual_mode=True),
        interrupt_on={"publish_memo": True},
        checkpointer=checkpointer,
    )


agent = build_agent()
