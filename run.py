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
