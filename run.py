import argparse
import logging
import os
from pathlib import Path

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from rich.console import Console
from rich.markdown import Markdown as RichMarkdown
from rich.panel import Panel
from rich.prompt import Prompt

from agent import DEFAULT_INTERRUPT_TOOLS, GATEABLE_TOOLS, build_agent

# LangChain logs its own "Error in X callback" warning before re-raising a
# handler exception (see DemoCallbackHandler.raise_error below) — harmless,
# but redundant with the Panel we render for the same exception, so quiet
# just this one logger rather than suppressing logging globally.
logging.getLogger("langchain_core.callbacks.manager").setLevel(logging.ERROR)

STATUS_GLYPH = {"pending": "○", "in_progress": "◐", "completed": "✓"}
STATUS_STYLE = {"pending": "dim", "in_progress": "yellow", "completed": "green"}

FILE_VERB = {"write_file": "wrote", "read_file": "read", "edit_file": "edited"}

SUBAGENT_COLOR = {
    "filings-analyst": "cyan",
    "news-analyst": "magenta",
    "financials-analyst": "green",
}

# Illustrative only, not billing-grade — update if OpenAI's published prices
# move. Per-million-token, (input, output). Models not listed here still get
# a token count in the summary, just no dollar estimate.
PRICING_PER_MILLION_TOKENS = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}

# Bounds one full CLI invocation (research + synthesis + any reject/retry
# cycles), not a single request or a fleet of users — this is a single-user
# demo script, so "per request/user/global" collapses to one knob.
#
# Raised from 150K after switching data/snapshots/ from terse illustrative
# summaries to real, denser 10-K/news content on 2026-07-14: a clean run
# with the real data now costs ~150K tokens on its own (a live run finished
# at 149,952/150,000, uncomfortably close), leaving almost no headroom for
# the lead's known tendency to occasionally re-read findings it already
# has in context despite being told not to.
DEFAULT_MAX_TOKENS = 200_000

# A super-step is one model-then-tools tick; a clean run takes roughly
# 10-16. 50 gives headroom for a reject-and-retry cycle or two while still
# catching a genuine infinite loop long before it burns real money.
RECURSION_LIMIT = 50


class TokenBudgetExceeded(Exception):
    """Raised when a run's cumulative token usage crosses --max-tokens."""


def _lookup_price(model_name: str) -> tuple[float, float] | None:
    """Match a dated model snapshot (e.g. "gpt-4o-mini-2024-07-18", what the
    API actually returns) against PRICING_PER_MILLION_TOKENS' bare model
    names. Longest key first so "gpt-4o-mini-..." doesn't false-match the
    "gpt-4o" entry before the more specific "gpt-4o-mini" one is tried."""
    for known_model in sorted(PRICING_PER_MILLION_TOKENS, key=len, reverse=True):
        if model_name.startswith(known_model):
            return PRICING_PER_MILLION_TOKENS[known_model]
    return None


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


class DemoCallbackHandler(BaseCallbackHandler):
    """Prints each tool call as it happens and tracks token usage/cost.

    Deep agents run subagents synchronously inside the `task` tool, and
    langgraph's config propagation (see the `task` tool's own comment in
    deepagents/middleware/subagents.py) forwards our callbacks into that
    nested run automatically — so this also sees each subagent's internal
    tool calls (read_filing, compute_ratios, ...), tagged via parent_run_id
    to the delegation that spawned them, and every model call across the
    lead and all three subagents for the token/cost total below.
    """

    # LangChain's callback manager swallows exceptions raised from handler
    # methods by default — logs "Error in X callback" and keeps going. A live
    # run confirmed this the hard way: on_llm_end's TokenBudgetExceeded was
    # silently logged three times while the run kept spending, only stopping
    # ~110K tokens later when the unrelated recursion_limit backstop tripped.
    # raise_error=True is what actually lets the exception propagate.
    raise_error = True

    def __init__(self, console: Console, max_tokens: int | None = None) -> None:
        self.console = console
        self.max_tokens = max_tokens
        self._subagent_by_run: dict = {}
        self.input_tokens = 0
        self.output_tokens = 0
        self.cost_usd = 0.0
        self.unpriced_models: set[str] = set()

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

    def on_llm_end(self, response, *, run_id, parent_run_id=None, **kwargs):
        for generation_list in response.generations:
            for generation in generation_list:
                message = getattr(generation, "message", None)
                usage = getattr(message, "usage_metadata", None) if message else None
                if not usage:
                    continue
                model_name = (message.response_metadata or {}).get("model_name", "")
                self.input_tokens += usage.get("input_tokens", 0)
                self.output_tokens += usage.get("output_tokens", 0)
                prices = _lookup_price(model_name)
                if prices:
                    input_price, output_price = prices
                    self.cost_usd += usage.get("input_tokens", 0) / 1_000_000 * input_price
                    self.cost_usd += usage.get("output_tokens", 0) / 1_000_000 * output_price
                elif model_name:
                    self.unpriced_models.add(model_name)

        if self.max_tokens is not None and self.total_tokens > self.max_tokens:
            raise TokenBudgetExceeded(
                f"Cumulative usage hit {self.total_tokens:,} tokens, over the "
                f"{self.max_tokens:,} cap (--max-tokens)."
            )

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    def print_usage_summary(self) -> None:
        cost_note = f", ~${self.cost_usd:.4f}" if self.cost_usd else ""
        if self.unpriced_models:
            cost_note += f" (no price on file for {', '.join(sorted(self.unpriced_models))})"
        self.console.print(
            f"[dim]tokens: {self.input_tokens:,} in / {self.output_tokens:,} out "
            f"/ {self.total_tokens:,} total{cost_note}[/dim]"
        )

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


def _generic_approval_panel(action_request: dict) -> Panel:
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
        console.print()
        console.print(_generic_approval_panel(action_request))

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
            decision = _handle_interrupt(console, action_request, args.auto_approve, ticker)
            result = agent.invoke(
                Command(resume={"decisions": [decision]}),
                config=config,
                version="v2",
            )

        final_message = _message_text(result.value["messages"][-1].content)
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
