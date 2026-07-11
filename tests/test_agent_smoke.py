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
