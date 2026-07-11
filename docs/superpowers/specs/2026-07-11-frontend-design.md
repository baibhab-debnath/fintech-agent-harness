# Analyst Desk — React Frontend

## Purpose

Give the Analyst Desk demo a primary "watch it run" surface beyond
LangGraph Studio's generic graph view and the terminal CLI: a small React
app that submits a ticker, shows the lead agent's live plan and subagent
progress, surfaces the `publish_memo` approval gate with an actual
approve/reject UI, and displays the finished memo. This is the
`deepagents` frontend SDK's whole reason to exist — the same
delegation/planning/interrupt primitives the backend already has, made
visible without hand-rolling a chat UI.

Studio keeps its role for the "here's the graph structure" walkthrough
beat of the talk; `run.py` stays as a no-Node fallback if venue wifi/npm
has problems. Neither of those changes in this spec — this is additive.

## Non-goals

- No changes to `agent.py`, `tools.py`, or the skill/memory work already
  built — the frontend is a pure consumer of the existing graph via the
  `langgraph dev` server.
- No deployment/hosting story — this runs locally (`npm run dev`)
  alongside `langgraph dev`, same as the rest of this repo's local-only
  demo posture.
- No support for arbitrary tickers in the UI — same two-ticker scope as
  the rest of the project (`COST`, `NVDA`).
- No end-to-end automated test of a live run (needs a real API key and a
  running server) — covered by manual browser verification instead, plus
  unit tests for the two pure-rendering components.
- `run.py` and `README.md`'s existing CLI section are not removed, only
  reordered so the frontend leads.

## Architecture

```
┌─────────────────────────┐        ┌──────────────────────────┐
│   frontend/ (Vite/React)│  HTTP  │   langgraph dev server    │
│   useStream() hook      │◄──────►│   (analyst_desk graph)    │
└─────────────────────────┘        └──────────────────────────┘
```

`useStream()` (deepagents' React SDK) connects to the same local
`langgraph dev` server the Studio UI already talks to — `apiUrl` pointed
at its port, `assistantId: "analyst_desk"` (the graph name from
`langgraph.json`). No new backend process; `langgraph dev` is the only
server involved.

The exact import path and the `submit`/interrupt-resume call signatures
will be confirmed against the installed npm package's own TypeScript
types during implementation — the fetched docs for this SDK were thinner
than the Python-side docs, so this is a "verify before coding" item
carried into the plan, the same discipline already applied to the
Python backend (`CompositeBackend` prefix-stripping, `FilesystemPermission`
being a dataclass, etc. were all caught this way).

**Known risk, checked and cleared:** a filed `deepagents` GitHub issue
(#554) reports that interrupt resume with `reject`/`edit` decisions is
broken *for interrupts configured on subagents themselves*. Our interrupt
is on `publish_memo`, a tool on the lead agent (`interrupt_on={"publish_memo":
True}` at the top-level `create_deep_agent` call) — not a subagent-level
interrupt — so this issue's described failure mode doesn't apply to our
reject-with-feedback path. Not verified end-to-end with a real API key,
same caveat as the rest of this project's LLM-dependent behavior.

## Components

One page, five pieces, in `frontend/src/`:

1. **`TickerForm`** — a `<select>` of `COST` / `NVDA` (matches the
   backend's actual supported tickers — no point letting the UI submit
   one that just errors) plus a submit button, disabled while a run is
   active. On submit, calls `stream.submit(...)` with a user message:
   `"Research {ticker} and write an investment memo."`
2. **`RunStatus`** — a derived status line: `Planning` → `Running` →
   `Waiting for approval` → `Done`, computed from `stream.isLoading`,
   whether a pending interrupt exists, and whether a final assistant
   message has arrived.
3. **`TodoList`** — renders the live `write_todos` state
   (`stream.values?.todos`) as a checklist with per-item status
   (`pending` / `in_progress` / `completed`).
4. **`SubagentCards`** — one card per subagent (`filings-analyst`,
   `news-analyst`, `financials-analyst`) showing live status from the
   stream's subagent map.
5. **`ApprovalPanel`** — shown when the stream reports a pending
   interrupt for `publish_memo`: displays the pending ticker + memo
   markdown preview from the interrupt's action args, an **Approve**
   button, and a **Reject** button that opens a feedback textarea and
   resumes with a `reject` decision carrying that message — this is the
   same path the memory demo (`reject-with-feedback` → lead updates
   `memory/AGENTS.md`) already depends on server-side.
6. **`MemoResult`** — once the run finishes with no pending interrupt,
   renders the final memo markdown from the last assistant message.

All five render inside one top-level `App` component that owns the
`useStream()` call and passes derived state down as props — no routing,
no global state library, this is a single page.

## Testing

- `TodoList` and `SubagentCards` get Vitest unit tests against mock
  props (no live stream needed) — pure rendering logic: given a list of
  todos/subagents with various statuses, the right text/status classes
  appear.
- Everything else (`TickerForm` submit, `ApprovalPanel` resume,
  `MemoResult`, and the end-to-end "submit ticker → watch it run →
  approve → see memo" flow) is manual browser verification against a
  real `langgraph dev` server with a real `OPENAI_API_KEY` — this can't
  be scripted without both of those, consistent with how the rest of
  this project's LLM-dependent paths are verified.

## Project structure

```
Fin-DA/
  frontend/
    package.json
    vite.config.ts
    index.html
    src/
      main.tsx
      App.tsx
      components/
        TickerForm.tsx
        RunStatus.tsx
        TodoList.tsx
        SubagentCards.tsx
        ApprovalPanel.tsx
        MemoResult.tsx
      components/__tests__/
        TodoList.test.tsx
        SubagentCards.test.tsx
    .env.example          # VITE_LANGGRAPH_API_URL
  README.md               # reordered: frontend leads, run.py as fallback
```
