import os
from pathlib import Path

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
        # The lead is free to insert the new preference anywhere in the file
        # (observed: right after the header, not appended at the end) as
        # long as it's additive — both the seeded lines and the new one
        # must survive.
        assert "Quantify risk in concrete terms" in updated_content
        assert "Never use definitive buy/sell language" in updated_content
        assert len(updated_content) > len(seeded_content)
    finally:
        memory_path.write_text(seeded_content)
