"""The human-in-the-loop approval flow: rendering an interrupted tool call
for review and collecting the reviewer's decision. Only invoked explicitly
from run.py's interrupt loop — contrast with progress.py, which fires
automatically as callbacks during agent.invoke()."""

from rich.console import Console
from rich.markdown import Markdown as RichMarkdown
from rich.panel import Panel
from rich.prompt import Prompt


def message_text(content: str | list) -> str:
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


def generic_approval_panel(action_request: dict) -> Panel:
    """Render an approval panel for any --require-approval tool that doesn't
    have its own custom rendering (publish_memo is the one exception, since
    its memo_markdown arg deserves real markdown, not a truncated key/value
    line like everything else here)."""
    lines = []
    for key, value in action_request["args"].items():
        text = str(value)
        if len(text) > 300:
            text = text[:300] + "…"
        lines.append(f"[bold]{key}:[/bold] {text}")
    return Panel(
        "\n".join(lines) if lines else "[dim](no arguments)[/dim]",
        title=f"Approve {action_request['name']}?",
        border_style="yellow",
    )


def handle_interrupt(console: Console, action_request: dict, auto_approve: bool, default_ticker: str) -> dict:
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
        console.print()
        console.print(generic_approval_panel(action_request))

    if auto_approve:
        console.print("[dim](auto-approved)[/dim]")
        return {"type": "approve"}

    choice = Prompt.ask("Approve (a) or reject with feedback (r)?", choices=["a", "r"], default="a")
    if choice == "r":
        reason = Prompt.ask("Feedback")
        return {"type": "reject", "message": reason}
    return {"type": "approve"}
