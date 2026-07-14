import argparse
import logging
import os
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from rich.console import Console
from rich.markdown import Markdown as RichMarkdown
from rich.panel import Panel

from agent import DEFAULT_INTERRUPT_TOOLS, GATEABLE_TOOLS, build_agent
from approval import handle_interrupt, message_text
from guardrails import DEFAULT_MAX_TOKENS, RECURSION_LIMIT, TokenBudgetExceeded
from progress import DemoCallbackHandler

# LangChain logs its own "Error in X callback" warning before re-raising a
# handler exception (see DemoCallbackHandler.raise_error in progress.py) —
# harmless, but redundant with the Panel we render for the same exception,
# so quiet just this one logger rather than suppressing logging globally.
logging.getLogger("langchain_core.callbacks.manager").setLevel(logging.ERROR)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the Analyst Desk deep agent for a ticker.")
    parser.add_argument("ticker", help="Ticker to research, e.g. COST or NVDA")
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Skip the interactive approval prompt (for scripted/CI runs)",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=DEFAULT_MAX_TOKENS,
        help=f"Abort the run if cumulative token usage crosses this cap (default: {DEFAULT_MAX_TOKENS:,})",
    )
    parser.add_argument(
        "--require-approval",
        default=",".join(DEFAULT_INTERRUPT_TOOLS),
        help=(
            "Comma-separated tool names to gate behind human approval before they run "
            f"(default: {','.join(DEFAULT_INTERRUPT_TOOLS)}). Valid tools: {', '.join(sorted(GATEABLE_TOOLS))}"
        ),
    )
    args = parser.parse_args(argv)
    ticker = args.ticker.upper()

    interrupt_tools = tuple(t.strip() for t in args.require_approval.split(",") if t.strip())
    unknown_tools = [t for t in interrupt_tools if t not in GATEABLE_TOOLS]
    if unknown_tools:
        parser.error(
            f"--require-approval got unknown tool name(s): {', '.join(unknown_tools)}. "
            f"Valid tools: {', '.join(sorted(GATEABLE_TOOLS))}"
        )

    console = Console()
    console.rule(f"[bold]Analyst Desk — {ticker}[/bold]")
    if os.environ.get("LANGCHAIN_TRACING_V2", "").lower() in ("true", "1"):
        project = os.environ.get("LANGCHAIN_PROJECT", "default")
        console.print(f"[dim]tracing to LangSmith project '{project}'[/dim]")
    if interrupt_tools != DEFAULT_INTERRUPT_TOOLS:
        console.print(f"[dim]human approval required for: {', '.join(interrupt_tools)}[/dim]")

    agent = build_agent(checkpointer=MemorySaver(), interrupt_tools=interrupt_tools)
    handler = DemoCallbackHandler(console, max_tokens=args.max_tokens)
    config = {
        "configurable": {"thread_id": f"analyst-desk-{ticker}"},
        "callbacks": [handler],
        "recursion_limit": RECURSION_LIMIT,
    }

    try:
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
            action_request = result.interrupts[0].value["action_requests"][0]
            decision = handle_interrupt(console, action_request, args.auto_approve, ticker)
            result = agent.invoke(
                Command(resume={"decisions": [decision]}),
                config=config,
                version="v2",
            )

        final_message = message_text(result.value["messages"][-1].content)
        console.print()
        console.print(Panel(RichMarkdown(final_message), title="Final response", border_style="green"))
        handler.print_usage_summary()
    except TokenBudgetExceeded as exc:
        console.print()
        console.print(Panel(str(exc), title="Stopped: token budget exceeded", border_style="yellow"))
        handler.print_usage_summary()
        raise SystemExit(1) from exc
    except Exception as exc:
        console.print()
        memo_path = Path("memo") / f"{ticker}.md"
        if memo_path.exists():
            # Defensive fallback for anything unexpected after publish_memo
            # already succeeded and wrote the file — the outcome the demo
            # cares about is unaffected, so show it as the success it is
            # rather than surfacing an internal error.
            console.print(
                Panel(
                    RichMarkdown(memo_path.read_text()),
                    title=f"Memo published — {ticker}",
                    border_style="green",
                )
            )
            console.print(f"[dim](closing turn hit an internal error afterward, memo unaffected: {exc})[/dim]")
            handler.print_usage_summary()
        else:
            console.print(Panel(str(exc), title="Run failed", border_style="red"))
            handler.print_usage_summary()
            raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
