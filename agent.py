import os

import httpx
from dotenv import load_dotenv
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from paths import REPO_ROOT

load_dotenv(REPO_ROOT / ".env")

from tools import (
    compute_ratios,
    publish_memo,
    read_filing,
    read_financials,
    read_news,
    save_house_preference,
)

WORKSPACE_ROOT = "workspace"

# The lead used to silently stop before calling publish_memo on gpt-4o-mini.
# The suspected cause wasn't model capability but context bloat: the lead
# was re-reading all three findings back from disk (write_file, then
# read_file) right before the final call, duplicating text already in
# context from the task() results. A live run confirmed that call needed
# 43K tokens against this account's 30K TPM cap for gpt-4o — an
# architecturally-impossible single request, not just a slow one. Dropping
# the read-back (see LEAD_SYSTEM_PROMPT step 3/4 — the lead now synthesizes
# directly from what task() already returned) cut that same call to ~9-10K
# tokens, well under the cap. LEAD_MODEL is currently gpt-4o-mini (mini was
# never confirmed reliable at this step on its own merits before the
# read-back fix — only suspected to also be a context-bloat casualty).
# Bump this to a larger model if mini turns out unreliable here on a clean
# test; the request-size blocker that made gpt-4o hit this account's TPM
# cap is already fixed either way.
# Routed through the Portkey gateway. The gateway rejects OpenAI SDK
# telemetry headers (x-stainless-*) and its default user-agent, so we use a
# custom httpx transport to strip them. Auth is via x-portkey-api-key header.
_PORTKEY_BASE_URL = os.environ.get("PORTKEY_BASE_URL") or "https://beats.beegrep.com/v1"
_PORTKEY_API_KEY = os.environ["PORTKEY_API_KEY"]


class _CleanHeadersTransport(httpx.BaseTransport):
    """Strips headers the Portkey gateway rejects before forwarding."""

    def __init__(self, api_key: str):
        self._wrapped = httpx.HTTPTransport()
        self._api_key = api_key

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        clean_headers = httpx.Headers()
        for k, v in request.headers.items():
            if k.startswith("x-stainless"):
                continue
            if k == "user-agent":
                clean_headers["user-agent"] = "analyst-desk/0.1.0"
            else:
                clean_headers[k] = v
        clean_headers["x-portkey-api-key"] = self._api_key
        request.headers = clean_headers
        return self._wrapped.handle_request(request)

    def close(self):
        self._wrapped.close()


class _PortkeyChatOpenAI(ChatOpenAI):
    """ChatOpenAI subclass that bypasses with_raw_response (broken with custom transports)."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        import json as _json
        from langchain_core.messages import AIMessage
        from langchain_core.outputs import ChatGeneration, ChatResult

        payload = self._get_request_payload(messages, stop=stop, **kwargs)
        payload.pop("stream", None)
        response = self.client.create(**payload)
        choice = response.choices[0].message

        tool_calls = []
        additional_kwargs = {}
        if choice.tool_calls:
            additional_kwargs["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in choice.tool_calls
            ]
            tool_calls = [
                {
                    "name": tc.function.name,
                    "args": _json.loads(tc.function.arguments),
                    "id": tc.id,
                    "type": "tool_call",
                }
                for tc in choice.tool_calls
            ]

        message = AIMessage(
            content=choice.content or "",
            additional_kwargs=additional_kwargs,
            tool_calls=tool_calls,
            response_metadata={"model_name": response.model},
        )
        generation = ChatGeneration(message=message)
        usage = response.usage
        llm_output = {
            "token_usage": {
                "prompt_tokens": usage.prompt_tokens if usage else 0,
                "completion_tokens": usage.completion_tokens if usage else 0,
                "total_tokens": usage.total_tokens if usage else 0,
            },
            "model_name": response.model,
        }
        return ChatResult(generations=[generation], llm_output=llm_output)


SUBAGENT_MODEL = _PortkeyChatOpenAI(
    model=os.environ["LLM_MODEL"],
    base_url=_PORTKEY_BASE_URL,
    api_key=SecretStr("pk-dummy"),
    http_client=httpx.Client(transport=_CleanHeadersTransport(_PORTKEY_API_KEY)),
)
LEAD_MODEL = SUBAGENT_MODEL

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
    "model": SUBAGENT_MODEL,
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
    "model": SUBAGENT_MODEL,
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
    "model": SUBAGENT_MODEL,
}

LEAD_SYSTEM_PROMPT = """You are the lead analyst at Analyst Desk, a research desk that turns a \
stock ticker into a short investment memo.

For each request:
1. Use write_todos to plan: delegate to filings-analyst, news-analyst, and \
   financials-analyst, write each finding to disk, read the memo-house-style skill, \
   then synthesize a memo.

Keep the todo list live as you work: call write_todos again every time you start or \
finish a step, marking it in_progress when you begin and completed when you're done. \
The user is watching this list update in real time to track progress — a list that \
stays frozen at "pending" after you've actually done the work is a bug, not a detail.

2. Delegate to all three subagents using the task tool, passing the ticker in each \
   task. Each subagent's reply IS its finding — you already have the full text of \
   each finding from the task result itself.
3. Write each finding to the filesystem for the record, using write_file: the \
   filings-analyst finding to /findings/filings.md, the news-analyst finding to \
   /findings/news.md, and the financials-analyst finding to /findings/financials.md. \
   This is a record-keeping step only. Do not read these files back with read_file, \
   do not edit them with edit_file, and do not write any other version of them — \
   write each one exactly once and move on. Use the finding text you already have \
   from step 2 for everything that follows.
4. Read the memo-house-style skill, then synthesize the memo using the three \
   findings you already have from step 2.
5. Call the publish_memo tool with the ticker and the full memo markdown text to \
   finalize it. This is the only way to finalize a memo. Never call write_file to \
   save the memo yourself, even to a /memos/ or /memo/ path — that skips the \
   required human approval step and the memo will never reach the reviewer. \
   publish_memo is the last tool call you make for a successful run.
6. If publish_memo comes back rejected with feedback, call save_house_preference \
   with that feedback text, then revise the memo using it and call publish_memo \
   again. Do not try to edit /memory/AGENTS.md yourself — save_house_preference \
   handles that.
"""


# Every tool name valid as a --require-approval target. Kept in sync with
# the toolset actually wired up below (task/write_todos/write_file/read_file/
# edit_file/ls/glob/grep come from deepagents itself; publish_memo and
# save_house_preference are ours) so run.py can validate the flag up front
# instead of a typo'd tool name silently never triggering an interrupt.
GATEABLE_TOOLS = frozenset(
    {
        "write_todos",
        "task",
        "ls",
        "read_file",
        "write_file",
        "edit_file",
        "glob",
        "grep",
        "publish_memo",
        "save_house_preference",
    }
)

DEFAULT_INTERRUPT_TOOLS = ("publish_memo", "save_house_preference")


def build_agent(checkpointer=None, interrupt_tools=DEFAULT_INTERRUPT_TOOLS):
    """Build the Analyst Desk graph.

    Callers (the CLI, tests) should pass an explicit checkpointer, e.g.
    `langgraph.checkpoint.memory.MemorySaver()`, for the interrupt/resume
    flow to work across separate `.invoke()` calls.

    `interrupt_tools` is the human-in-the-loop gate list: any tool name in
    it pauses the graph for approval before that tool actually runs.
    Defaults to `publish_memo` (the one irreversible action) and
    `save_house_preference` (the other tool with effects that outlast the
    current run, since it persists to memory/AGENTS.md and silently shapes
    every future run) — extending coverage further is just adding a name.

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
        model=LEAD_MODEL,
        system_prompt=LEAD_SYSTEM_PROMPT,
        subagents=[FILINGS_ANALYST, NEWS_ANALYST, FINANCIALS_ANALYST],
        tools=[publish_memo, save_house_preference],
        backend=backend,
        skills=["/skills/"],
        memory=["/memory/AGENTS.md"],
        permissions=[
            FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny"),
            # Memory writes go exclusively through save_house_preference (a plain
            # Python append), not the generic write_file/edit_file tools — a live
            # test run showed the model can badly corrupt a file via edit_file's
            # find/replace when asked to hand-edit it.
            FilesystemPermission(operations=["write"], paths=["/memory/**"], mode="deny"),
        ],
        # edit_file's find/replace corruption isn't unique to /memory/AGENTS.md
        # above: a live CLI run on 2026-07-12 showed the lead call edit_file on
        # a /findings/*.md file it had just written (despite LEAD_SYSTEM_PROMPT
        # step 3 explicitly forbidding it), and that single call ballooned a
        # ~1KB file to 405MB, spiking process memory into the tens of GB and
        # getting it OOM-killed. There's no FilesystemPermission left to deny
        # this with — operations only distinguishes "read"/"write", not
        # individual tools, and write_file must stay allowed on /findings/ for
        # the one-time record-keeping write. gpt-4o-mini doesn't reliably honor
        # the prompt-level ban either. If this recurs, the real fix is either
        # upstream in deepagents' edit_file implementation, or a public API to
        # drop individual tools from the agent's toolset (doesn't exist yet).
        interrupt_on={tool: True for tool in interrupt_tools},
        checkpointer=checkpointer,
    )
