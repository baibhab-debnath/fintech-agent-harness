import argparse
from pathlib import Path

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from rich.console import Console
from rich.markdown import Markdown as RichMarkdown
from rich.panel import Panel
from rich.prompt import Prompt

from agent import build_agent

STATUS_GLYPH = {"pending": "○", "in_progress": "◐", "completed": "✓"}
STATUS_STYLE = {"pending": "dim", "in_progress": "yellow", "completed": "green"}

FILE_VERB = {"write_file": "wrote", "read_file": "read", "edit_file": "edited"}


def _message_text(content: str | list) -> str:
    """Coerce a message's `.content` to plain text for rich.markdown.Markdown.

    `BaseMessage.content` is typed `str | list[str | dict]` — a closing
    AIMessage can legitimately come back as a list of content blocks rather
    than a plain string. `rich`'s Markdown renderer (via `markdown_it`)
    requires a `str` and raises `TypeError` on anything else, which is
    exactly the "Input data should be a string, not <class 'list'>" crash
    seen after publish_memo: this function was passing `.content` straight
    into RichMarkdown() unchecked.
    """
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict):
            parts.append(block.get("text", ""))
    return "\n".join(parts)

SUBAGENT_COLOR = {
    "filings-analyst": "cyan",
    "news-analyst": "magenta",
    "financials-analyst": "green",
}


class DemoCallbackHandler(BaseCallbackHandler):
    """Prints each tool call as it happens.

    Deep agents run subagents synchronously inside the `task` tool, and
    langgraph's config propagation (see the `task` tool's own comment in
    deepagents/middleware/subagents.py) forwards our callbacks into that
    nested run automatically — so this also sees each subagent's internal
    tool calls (read_filing, compute_ratios, ...), tagged via parent_run_id
    to the delegation that spawned them.
    """

    def __init__(self, console: Console) -> None:
        self.console = console
        self._subagent_by_run: dict = {}

    def _nested_label(self, parent_run_id):
        subagent = self._subagent_by_run.get(parent_run_id)
        if not subagent:
            return "", ""
        color = SUBAGENT_COLOR.get(subagent, "white")
        return "  ", f"[{color}]{subagent}[/{color}] "

    def on_tool_start(self, serialized, input_str, *, run_id, parent_run_id=None, inputs=None, **kwargs):
        name = serialized.get("name", "tool")
        call_args = inputs or {}
        indent, prefix = self._nested_label(parent_run_id)

        if name == "task":
            subagent = call_args.get("subagent_type", "subagent")
            self._subagent_by_run[run_id] = subagent
            color = SUBAGENT_COLOR.get(subagent, "white")
            self.console.print(f"[bold {color}]→ delegating to {subagent}[/bold {color}]")
        elif name == "write_todos":
            self._print_todos(call_args.get("todos", []))
        elif name in FILE_VERB:
            path = call_args.get("file_path", "")
            self.console.print(f"{indent}[dim]{prefix}{FILE_VERB[name]} {path}[/dim]")
        elif name == "save_house_preference":
            self.console.print(f"{indent}[dim]{prefix}saving house preference[/dim]")
        elif name == "publish_memo":
            pass  # rendered explicitly by the approval panel in main()
        else:
            self.console.print(f"{indent}[dim]{prefix}{name}[/dim]")

    def on_tool_end(self, output, *, run_id, parent_run_id=None, **kwargs):
        subagent = self._subagent_by_run.pop(run_id, None)
        if subagent:
            color = SUBAGENT_COLOR.get(subagent, "white")
            self.console.print(f"[{color}]✓ {subagent} done[/{color}]")

    def on_tool_error(self, error, *, run_id, parent_run_id=None, **kwargs):
        subagent = self._subagent_by_run.pop(run_id, None)
        label = f"{subagent} " if subagent else ""
        self.console.print(f"[bold red]✗ {label}failed: {error}[/bold red]")

    def _print_todos(self, todos):
        if not todos:
            return
        lines = []
        for todo in todos:
            status = todo.get("status", "pending")
            glyph = STATUS_GLYPH.get(status, "○")
            style = STATUS_STYLE.get(status, "dim")
            lines.append(f"[{style}]{glyph} {todo.get('content', '')}[/{style}]")
        self.console.print(Panel("\n".join(lines), title="Plan", border_style="blue", expand=False))


def _handle_interrupt(console: Console, action_request: dict, auto_approve: bool, default_ticker: str) -> dict:
    if action_request["name"] == "publish_memo":
        memo_args = action_request["args"]
        console.print()
        console.print(
            Panel(
                RichMarkdown(memo_args.get("memo_markdown", "")),
                title=f"Approve memo for {memo_args.get('ticker', default_ticker)}?",
                border_style="yellow",
            )
        )
    else:
        console.print(f"\n[bold]--- Approval requested: {action_request['name']} ---[/bold]")
        console.print(action_request["args"])

    if auto_approve:
        console.print("[dim](auto-approved)[/dim]")
        return {"type": "approve"}

    choice = Prompt.ask("Approve (a) or reject with feedback (r)?", choices=["a", "r"], default="a")
    if choice == "r":
        reason = Prompt.ask("Feedback")
        return {"type": "reject", "message": reason}
    return {"type": "approve"}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the Analyst Desk deep agent for a ticker.")
    parser.add_argument("ticker", help="Ticker to research, e.g. COST or NVDA")
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Skip the interactive approval prompt (for scripted/CI runs)",
    )
    args = parser.parse_args(argv)
    ticker = args.ticker.upper()

    console = Console()
    console.rule(f"[bold]Analyst Desk — {ticker}[/bold]")

    agent = build_agent(checkpointer=MemorySaver())
    config = {
        "configurable": {"thread_id": f"analyst-desk-{ticker}"},
        "callbacks": [DemoCallbackHandler(console)],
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
            decision = _handle_interrupt(console, action_request, args.auto_approve, ticker)
            result = agent.invoke(
                Command(resume={"decisions": [decision]}),
                config=config,
                version="v2",
            )

        final_message = _message_text(result.value["messages"][-1].content)
        console.print()
        console.print(Panel(RichMarkdown(final_message), title="Final response", border_style="green"))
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
        else:
            console.print(Panel(str(exc), title="Run failed", border_style="red"))
            raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
