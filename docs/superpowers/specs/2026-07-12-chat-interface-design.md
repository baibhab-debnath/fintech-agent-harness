# Analyst Desk — Chat Interface

## Purpose

Replace the dashboard-style frontend (ticker `<select>`, separate Plan /
Subagents / Approval / Memo sections) with a single scrolling chat feed:
your message, then every tool call the lead makes rendered as a card in
call order, then its final text. A free-text box replaces the ticker
picker. This is a full UI paradigm change, not an incremental tweak —
Studio still exists separately for the "here's the graph structure" beat
of the talk; this only changes the custom frontend.

## Non-goals

- No changes to `agent.py`, `tools.py`, or the backend graph — this is a
  pure frontend consumer of the same `langgraph dev` server via the same
  `assistantId: "analyst_desk"`.
- No nested rendering of each subagent's own internal tool calls
  (`read_filing`, `compute_ratios`, etc.) — those live in a per-subagent
  namespace, not the root `toolCalls` array. The `task` card's finding
  text already summarizes what each subagent did; drilling into their
  internals is out of scope (confirmed with the user).
- No exact chronological interleaving of text messages and tool calls —
  correlating message-embedded tool-call blocks with the `toolCalls`
  array by id is real complexity for a feed where the lead is
  tool-call-heavy and text-light anyway. Render order is: your message →
  every root tool call in call order → the lead's final text if any.
- No streaming token-by-token text rendering — `stream.messages` already
  gives full-turn text; this spec doesn't add partial-token UI.

## Architecture

Two `useStream` projections drive the whole feed:

- `stream.messages: BaseMessage[]` — the conversational text (your
  submitted message, any plain text the lead writes).
- `stream.toolCalls: AssembledToolCall[]` — every **root-namespace** tool
  call the lead makes directly: `write_todos`, `task` (×3, one per
  subagent), `write_file`/`read_file` (×3, saving/reading findings), and
  `publish_memo`. Each entry has `name`, `callId`, `args`, `output`,
  `status: "running" | "finished" | "error"` — confirmed against the
  installed `@langchain/langgraph-sdk` types
  (`client/stream/handles/tools.d.ts`), exported directly from
  `@langchain/react`.

No new backend surface — `stream.interrupt`/`stream.respond` still drive
the `publish_memo` approval exactly as today; the interrupt just renders
as a card in the feed instead of a standalone panel.

## Components

`frontend/src/`:

- **`App.tsx`** — owns the single `useStream()` call, builds the ordered
  list of feed entries, renders `ChatFeed` + `ChatInput`.
- **`components/ChatFeed.tsx`** — renders, in order: your submitted
  message (`ChatMessage`), each tool call from `stream.toolCalls`
  (`ToolCallCard`, dispatched by `name`), then the lead's final text
  (`ChatMessage`) if the last message is an assistant turn with string
  content. `write_todos` is special-cased: only the **last** occurrence
  in the array renders a card (using the live `stream.values.todos`
  snapshot) — earlier calls are skipped, since rendering one near-
  identical todo card per incremental update (now that the lead updates
  it continuously, per the earlier prompt fix) would just repeat the
  same list five times.
- **`components/ChatMessage.tsx`** — a single bubble: role (`user` /
  `assistant`) + text content.
- **`components/ToolCallCard.tsx`** — dispatcher: renders `TodoCard` for
  `write_todos`, `DelegationCard` for `task`, `FileCard` for
  `write_file`/`read_file`, `PublishMemoCard` for `publish_memo`. Falls
  back to a generic name+status line for any other tool name so nothing
  silently disappears if the backend ever adds one.
- **`components/TodoCard.tsx`** — the existing todo checklist (reusing
  `TodoList`'s glyph styling), wrapped in a card frame.
- **`components/DelegationCard.tsx`** — subagent name (from
  `args.subagent_type`) + status glyph + finding text (`output`) once
  `status === "finished"`.
- **`components/FileCard.tsx`** — one compact line: `wrote /findings/filings.md`
  or `read /findings/filings.md`, derived from `name` and
  `args.file_path`.
- **`components/PublishMemoCard.tsx`** — while `status === "running"`
  and a matching interrupt is pending: memo preview + Approve/Reject
  (reusing the current `ApprovalPanel` approve/reject logic and
  `stream.respond` calls). Once `status === "finished"`: static card,
  memo text, "Published" label. This replaces `ApprovalPanel` and
  `MemoResult` as separate components.
- **`components/ErrorCard.tsx`** — replaces the standalone error banner;
  renders inline in the feed when `stream.error` is set, same message
  text as before.
- **`components/ChatInput.tsx`** — replaces `TickerForm` entirely: a
  free-text `<input>`/`<textarea>` + send button. Submits whatever you
  typed verbatim as the message content — no template, no ticker
  constraint. Disabled while a run is active or an approval is pending,
  same as the current ticker form's disabled logic.

**Removed**: `TickerForm.tsx`, `RunStatus.tsx` (its role — "what's
happening right now" — is now obvious from which tool call is still
`running` in the feed, so a separate status line is redundant),
`SubagentCards.tsx` (superseded by `DelegationCard`), `ApprovalPanel.tsx`
and `MemoResult.tsx` (superseded by `PublishMemoCard`). `TodoList.tsx`'s
rendering logic is kept but wrapped by the new `TodoCard.tsx` rather than
used as a standalone section.

## Testing

- Unit tests (Vitest, no live backend) for the pieces that are pure
  rendering logic given mock props: `TodoCard` (reuses `TodoList`'s
  existing test coverage), `DelegationCard` (renders name + status +
  finding text correctly per status), `FileCard` (renders the right verb
  + path), `ErrorCard`.
- `ChatFeed`'s ordering logic (last-write_todos-only, message-then-
  toolcalls-then-final-text) gets a unit test against a hand-built mock
  `toolCalls`/`messages` array — this is the one piece of real logic
  worth covering beyond pure rendering.
- Everything `useStream`-dependent (`PublishMemoCard`'s approve/reject
  calling `stream.respond`, `ChatInput`'s submit calling `stream.submit`,
  the full live feed) is manual browser verification against a real
  `langgraph dev` server, consistent with how the rest of this project's
  live-stream behavior has been verified.

## Project structure changes

```
frontend/src/
  App.tsx                          # rewritten: builds feed entries, no more section-by-section layout
  components/
    ChatFeed.tsx                   # new
    ChatFeed.test.tsx              # new
    ChatMessage.tsx                # new
    ChatInput.tsx                  # new, replaces TickerForm.tsx
    ToolCallCard.tsx                # new, dispatcher
    TodoCard.tsx                    # new, wraps TodoList's existing rendering
    TodoCard.test.tsx               # new (or keep TodoList.test.tsx if logic stays in TodoList)
    DelegationCard.tsx              # new, replaces SubagentCards.tsx
    DelegationCard.test.tsx         # new
    FileCard.tsx                    # new
    FileCard.test.tsx               # new
    PublishMemoCard.tsx             # new, replaces ApprovalPanel.tsx + MemoResult.tsx
    ErrorCard.tsx                   # new, replaces the App.tsx error banner
    ErrorCard.test.tsx              # new
  # removed: TickerForm.tsx, RunStatus.tsx, RunStatus.test.tsx,
  #          SubagentCards.tsx, SubagentCards.test.tsx,
  #          ApprovalPanel.tsx, MemoResult.tsx
```
