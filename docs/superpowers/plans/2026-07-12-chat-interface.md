# Analyst Desk Chat Interface Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the dashboard frontend (ticker select, separate Plan/Subagents/Approval/Memo panels) with a single scrolling chat feed built from `stream.messages` + `stream.toolCalls`, per `docs/superpowers/specs/2026-07-12-chat-interface-design.md`.

**Architecture:** `App.tsx` owns the one `useStream()` call and passes `messages`/`toolCalls`/`error` to `ChatFeed`, which renders your message, then every root tool call as a card (dispatched by name via `ToolCallCard`), then the lead's final text. `ChatInput` replaces the ticker form with free text.

**Tech Stack:** Same as the rest of the frontend — `@langchain/react`, React 19, Vite, TypeScript, Vitest + `@testing-library/react`.

## Global Constraints

- `stream.toolCalls` entries are typed as plain `AssembledToolCall` (`name: string`, `callId: string`, `args: unknown`, `output: unknown`, `status: "running" | "finished" | "error"`) — confirmed the generic doesn't narrow further without a DeepAgent type brand, so every card casts `args`/`output` itself via the small per-tool arg types in `types.ts`.
- Verified tool argument field names against the installed Python source (not guessed): `task` → `{description, subagent_type}`; `write_file`/`read_file` → `{file_path, content?}`; `write_todos` → `{todos: Todo[]}`; `publish_memo` → `{ticker, memo_markdown}` (our own tool).
- Only the **last** `write_todos` call in `stream.toolCalls` renders a card — earlier ones are filtered out. All other tool calls render every occurrence.
- Message/tool-call ordering is NOT chronologically interleaved (accepted simplification, see spec's Non-goals): render order is your message(s) → tool calls in call order → the lead's final assistant text, if any.
- No changes to `agent.py`, `tools.py`, or `langgraph.json` — backend is untouched.
- Subagents' own internal tool calls are out of scope — only root-namespace `stream.toolCalls` are rendered.

---

### Task 1: Types and pure card components

**Files:**
- Modify: `frontend/src/types.ts`
- Create: `frontend/src/components/TodoCard.tsx`
- Create: `frontend/src/components/DelegationCard.tsx`
- Create: `frontend/src/components/DelegationCard.test.tsx`
- Create: `frontend/src/components/FileCard.tsx`
- Create: `frontend/src/components/FileCard.test.tsx`
- Create: `frontend/src/components/ErrorCard.tsx`
- Create: `frontend/src/components/ErrorCard.test.tsx`

**Interfaces:**
- Consumes: `Todo` (existing, from `types.ts`); `TodoList` (existing, from `components/TodoList.tsx`, unchanged).
- Produces: `TaskToolArgs`, `FileToolArgs`, `WriteTodosArgs`, `PublishMemoArgs` types (from `types.ts`), and `TodoCard`, `DelegationCard`, `FileCard`, `ErrorCard` components — all consumed by Task 3's `ToolCallCard`.

- [ ] **Step 1: Extend `frontend/src/types.ts`**

Replace the `PublishMemoActionRequest`/`PublishMemoInterruptValue` section and add new types. Full new file content:

```typescript
export interface Todo {
  content: string;
  status: "pending" | "in_progress" | "completed";
}

export interface AnalystDeskState {
  todos?: Todo[];
  messages?: Array<{ role: string; content: string }>;
}

export interface PublishMemoArgs {
  ticker: string;
  memo_markdown: string;
}

export interface PublishMemoActionRequest {
  name: string;
  args: PublishMemoArgs;
}

export interface PublishMemoInterruptValue {
  action_requests: PublishMemoActionRequest[];
}

export interface TaskToolArgs {
  description: string;
  subagent_type: string;
}

export interface FileToolArgs {
  file_path: string;
  content?: string;
}

export interface WriteTodosArgs {
  todos: Todo[];
}
```

- [ ] **Step 2: Write `frontend/src/components/TodoCard.tsx`**

```tsx
import { TodoList } from "./TodoList";
import type { Todo } from "../types";

export function TodoCard({ todos }: { todos: Todo[] }) {
  return (
    <div className="card todo-card">
      <h3 className="card-title">Plan</h3>
      <TodoList todos={todos} />
    </div>
  );
}
```

- [ ] **Step 3: Write the failing tests for `DelegationCard`, `FileCard`, `ErrorCard`**

`frontend/src/components/DelegationCard.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { AssembledToolCall } from "@langchain/react";
import { DelegationCard } from "./DelegationCard";

function makeCall(overrides: Partial<AssembledToolCall>): AssembledToolCall {
  return {
    name: "task",
    callId: "1",
    id: "1",
    namespace: [],
    input: { description: "Research COST", subagent_type: "filings-analyst" },
    args: { description: "Research COST", subagent_type: "filings-analyst" },
    output: null,
    status: "running",
    error: undefined,
    ...overrides,
  };
}

describe("DelegationCard", () => {
  it("shows the subagent name while running, with no finding yet", () => {
    render(<DelegationCard toolCall={makeCall({})} />);
    expect(screen.getByText("filings-analyst")).toBeTruthy();
  });

  it("shows the finding text once finished", () => {
    render(
      <DelegationCard
        toolCall={makeCall({ status: "finished", output: "Costco is a warehouse retailer." })}
      />,
    );
    expect(screen.getByText("Costco is a warehouse retailer.")).toBeTruthy();
  });
});
```

`frontend/src/components/FileCard.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { AssembledToolCall } from "@langchain/react";
import { FileCard } from "./FileCard";

function makeCall(name: string, filePath: string): AssembledToolCall {
  return {
    name,
    callId: "1",
    id: "1",
    namespace: [],
    input: { file_path: filePath },
    args: { file_path: filePath },
    output: null,
    status: "finished",
    error: undefined,
  };
}

describe("FileCard", () => {
  it("labels a write_file call as 'wrote'", () => {
    render(<FileCard toolCall={makeCall("write_file", "/findings/filings.md")} />);
    expect(screen.getByText("/findings/filings.md")).toBeTruthy();
    expect(screen.getByText(/wrote/)).toBeTruthy();
  });

  it("labels a read_file call as 'read'", () => {
    render(<FileCard toolCall={makeCall("read_file", "/findings/news.md")} />);
    expect(screen.getByText(/read/)).toBeTruthy();
  });
});
```

`frontend/src/components/ErrorCard.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ErrorCard } from "./ErrorCard";

describe("ErrorCard", () => {
  it("renders the error text", () => {
    render(<ErrorCard error={new Error("boom")} />);
    expect(screen.getByText(/boom/)).toBeTruthy();
  });
});
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './DelegationCard'` / `'./FileCard'` / `'./ErrorCard'`.

- [ ] **Step 5: Write `frontend/src/components/DelegationCard.tsx`**

```tsx
import type { AssembledToolCall } from "@langchain/react";
import type { TaskToolArgs } from "../types";

const STATUS_GLYPH: Record<AssembledToolCall["status"], string> = {
  running: "●",
  finished: "✓",
  error: "✗",
};

export function DelegationCard({ toolCall }: { toolCall: AssembledToolCall }) {
  const args = toolCall.args as TaskToolArgs;
  const finding = typeof toolCall.output === "string" ? toolCall.output : null;

  return (
    <div className={`card delegation-card delegation-${toolCall.status}`}>
      <div className="card-title">
        <span className="glyph" aria-hidden="true">
          {STATUS_GLYPH[toolCall.status]}
        </span>
        {args.subagent_type}
      </div>
      {finding && <p className="delegation-finding">{finding}</p>}
    </div>
  );
}
```

- [ ] **Step 6: Write `frontend/src/components/FileCard.tsx`**

```tsx
import type { AssembledToolCall } from "@langchain/react";
import type { FileToolArgs } from "../types";

export function FileCard({ toolCall }: { toolCall: AssembledToolCall }) {
  const args = toolCall.args as FileToolArgs;
  const verb = toolCall.name === "write_file" ? "wrote" : "read";

  return (
    <p className="file-card">
      {verb} <code>{args.file_path}</code>
    </p>
  );
}
```

- [ ] **Step 7: Write `frontend/src/components/ErrorCard.tsx`**

```tsx
export function ErrorCard({ error }: { error: unknown }) {
  return <p className="error-card">{String(error)}</p>;
}
```

- [ ] **Step 8: Run tests to verify they pass**

Run: `cd frontend && npm test`
Expected: all tests pass (existing `TodoList`/`SubagentCards`/`RunStatus` tests plus the 4 new ones — `SubagentCards`/`RunStatus` are removed in Task 4, not yet).

- [ ] **Step 9: Commit**

```bash
git add frontend/src/types.ts frontend/src/components/TodoCard.tsx frontend/src/components/DelegationCard.tsx frontend/src/components/DelegationCard.test.tsx frontend/src/components/FileCard.tsx frontend/src/components/FileCard.test.tsx frontend/src/components/ErrorCard.tsx frontend/src/components/ErrorCard.test.tsx
git commit -m "feat: add chat card types and pure card components (todo/delegation/file/error)"
```

---

### Task 2: Publish-memo card, chat message, and chat input

**Files:**
- Create: `frontend/src/components/PublishMemoCard.tsx`
- Create: `frontend/src/components/ChatMessage.tsx`
- Create: `frontend/src/components/ChatInput.tsx`

**Interfaces:**
- Consumes: `PublishMemoArgs` from `types.ts` (Task 1).
- Produces: `PublishMemoCard`, `ChatMessage`, `ChatInput` components — consumed by Task 3's `ToolCallCard`/`ChatFeed` and Task 4's `App.tsx`.

These three are `useStream`-dependent (interrupt approval, live message rendering, submit) and are covered by manual verification in Task 5, per the spec's testing section — no new automated tests in this task.

- [ ] **Step 1: Write `frontend/src/components/PublishMemoCard.tsx`**

```tsx
import { useState } from "react";
import type { AssembledToolCall } from "@langchain/react";
import type { PublishMemoArgs } from "../types";

interface PublishMemoCardProps {
  toolCall: AssembledToolCall;
  onApprove: () => void;
  onReject: (message: string) => void;
}

export function PublishMemoCard({ toolCall, onApprove, onReject }: PublishMemoCardProps) {
  const [rejecting, setRejecting] = useState(false);
  const [feedback, setFeedback] = useState("");
  const args = toolCall.args as PublishMemoArgs;

  if (toolCall.status === "finished") {
    return (
      <div className="card memo-card">
        <h3 className="card-title">Memo published — {args.ticker}</h3>
        <pre className="memo-preview">{args.memo_markdown}</pre>
      </div>
    );
  }

  return (
    <div className="card memo-card memo-card-pending">
      <h3 className="card-title">Approve memo for {args.ticker}?</h3>
      <pre className="memo-preview">{args.memo_markdown}</pre>
      {rejecting ? (
        <div className="reject-form">
          <textarea
            value={feedback}
            onChange={(event) => setFeedback(event.target.value)}
            placeholder="What should change?"
            autoFocus
          />
          <div className="approval-actions">
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onReject(feedback)}
              disabled={feedback.trim().length === 0}
            >
              Send feedback
            </button>
            <button type="button" className="btn btn-ghost" onClick={() => setRejecting(false)}>
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <div className="approval-actions">
          <button type="button" className="btn btn-primary" onClick={onApprove}>
            Approve
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => setRejecting(true)}>
            Reject
          </button>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Write `frontend/src/components/ChatMessage.tsx`**

```tsx
import type { BaseMessage } from "@langchain/core/messages";

export function ChatMessage({ message }: { message: BaseMessage }) {
  const role = message.getType() === "human" ? "user" : "assistant";
  const content = typeof message.content === "string" ? message.content : "";

  if (!content) return null;

  return (
    <div className={`chat-message chat-message-${role}`}>
      <p>{content}</p>
    </div>
  );
}
```

- [ ] **Step 3: Write `frontend/src/components/ChatInput.tsx`**

```tsx
import { useState, type FormEvent } from "react";

interface ChatInputProps {
  onSubmit: (text: string) => void;
  disabled: boolean;
}

export function ChatInput({ onSubmit, disabled }: ChatInputProps) {
  const [text, setText] = useState("");

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = text.trim();
    if (!trimmed) return;
    onSubmit(trimmed);
    setText("");
  }

  return (
    <form className="chat-input" onSubmit={handleSubmit}>
      <input
        type="text"
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder='e.g. "Research COST and write an investment memo."'
        disabled={disabled}
      />
      <button
        type="submit"
        className="btn btn-primary"
        disabled={disabled || text.trim().length === 0}
      >
        Send
      </button>
    </form>
  );
}
```

- [ ] **Step 4: Type-check**

Run: `cd frontend && npx tsc -b --noEmit`
Expected: no output, exit code 0.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/PublishMemoCard.tsx frontend/src/components/ChatMessage.tsx frontend/src/components/ChatInput.tsx
git commit -m "feat: add publish-memo card, chat message, and chat input components"
```

---

### Task 3: Tool-call dispatcher and the chat feed

**Files:**
- Create: `frontend/src/components/ToolCallCard.tsx`
- Create: `frontend/src/components/ChatFeed.tsx`
- Create: `frontend/src/components/ChatFeed.test.tsx`

**Interfaces:**
- Consumes: `TodoCard`, `DelegationCard`, `FileCard`, `PublishMemoCard`, `ChatMessage`, `ErrorCard` (Tasks 1–2); `WriteTodosArgs` from `types.ts`.
- Produces: `ChatFeed` component and its exported `visibleToolCalls(toolCalls: AssembledToolCall[]): AssembledToolCall[]` helper — consumed by Task 4's `App.tsx`.

- [ ] **Step 1: Write `frontend/src/components/ToolCallCard.tsx`**

```tsx
import type { AssembledToolCall } from "@langchain/react";
import { TodoCard } from "./TodoCard";
import { DelegationCard } from "./DelegationCard";
import { FileCard } from "./FileCard";
import { PublishMemoCard } from "./PublishMemoCard";
import type { WriteTodosArgs } from "../types";

interface ToolCallCardProps {
  toolCall: AssembledToolCall;
  onApprove: () => void;
  onReject: (message: string) => void;
}

export function ToolCallCard({ toolCall, onApprove, onReject }: ToolCallCardProps) {
  switch (toolCall.name) {
    case "write_todos":
      return <TodoCard todos={(toolCall.args as WriteTodosArgs).todos} />;
    case "task":
      return <DelegationCard toolCall={toolCall} />;
    case "write_file":
    case "read_file":
      return <FileCard toolCall={toolCall} />;
    case "publish_memo":
      return <PublishMemoCard toolCall={toolCall} onApprove={onApprove} onReject={onReject} />;
    default:
      return (
        <p className="file-card">
          {toolCall.name}: {toolCall.status}
        </p>
      );
  }
}
```

- [ ] **Step 2: Write the failing test for `visibleToolCalls`**

`frontend/src/components/ChatFeed.test.tsx`:

```tsx
import { describe, expect, it } from "vitest";
import type { AssembledToolCall } from "@langchain/react";
import { visibleToolCalls } from "./ChatFeed";

function makeCall(name: string, callId: string): AssembledToolCall {
  return {
    name,
    callId,
    id: callId,
    namespace: [],
    input: {},
    args: {},
    output: null,
    status: "finished",
    error: undefined,
  };
}

describe("visibleToolCalls", () => {
  it("keeps only the last write_todos call, preserving overall order", () => {
    const calls = [
      makeCall("write_todos", "1"),
      makeCall("task", "2"),
      makeCall("write_todos", "3"),
      makeCall("publish_memo", "4"),
    ];

    const result = visibleToolCalls(calls);

    expect(result.map((call) => call.callId)).toEqual(["2", "3", "4"]);
  });

  it("keeps all non-write_todos calls untouched", () => {
    const calls = [makeCall("task", "1"), makeCall("write_file", "2")];
    expect(visibleToolCalls(calls)).toEqual(calls);
  });

  it("returns an empty array unchanged", () => {
    expect(visibleToolCalls([])).toEqual([]);
  });
});
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './ChatFeed'`.

- [ ] **Step 4: Write `frontend/src/components/ChatFeed.tsx`**

```tsx
import type { AssembledToolCall } from "@langchain/react";
import type { BaseMessage } from "@langchain/core/messages";
import { ChatMessage } from "./ChatMessage";
import { ToolCallCard } from "./ToolCallCard";
import { ErrorCard } from "./ErrorCard";

interface ChatFeedProps {
  messages: BaseMessage[];
  toolCalls: AssembledToolCall[];
  error: unknown;
  onApprove: () => void;
  onReject: (message: string) => void;
}

export function visibleToolCalls(toolCalls: AssembledToolCall[]): AssembledToolCall[] {
  const lastWriteTodosIndex = toolCalls.reduce(
    (last, call, index) => (call.name === "write_todos" ? index : last),
    -1,
  );

  return toolCalls.filter((call, index) => {
    if (call.name !== "write_todos") return true;
    return index === lastWriteTodosIndex;
  });
}

export function ChatFeed({ messages, toolCalls, error, onApprove, onReject }: ChatFeedProps) {
  const userMessages = messages.filter((message) => message.getType() === "human");
  const lastMessage = messages[messages.length - 1];
  const finalText =
    lastMessage?.getType() === "ai" && typeof lastMessage.content === "string"
      ? lastMessage.content
      : null;

  return (
    <div className="chat-feed">
      {userMessages.map((message, index) => (
        <ChatMessage key={index} message={message} />
      ))}
      {visibleToolCalls(toolCalls).map((toolCall) => (
        <ToolCallCard
          key={toolCall.callId}
          toolCall={toolCall}
          onApprove={onApprove}
          onReject={onReject}
        />
      ))}
      {error !== undefined && <ErrorCard error={error} />}
      {finalText && <ChatMessage message={lastMessage} />}
    </div>
  );
}
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd frontend && npm test`
Expected: all tests pass.

- [ ] **Step 6: Type-check**

Run: `cd frontend && npx tsc -b --noEmit`
Expected: no output, exit code 0.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/components/ToolCallCard.tsx frontend/src/components/ChatFeed.tsx frontend/src/components/ChatFeed.test.tsx
git commit -m "feat: add tool-call dispatcher and chat feed with write_todos dedup"
```

---

### Task 4: Rewire App.tsx, remove superseded components, rewrite CSS

**Files:**
- Modify: `frontend/src/App.tsx` (full rewrite)
- Modify: `frontend/src/App.css` (full rewrite)
- Delete: `frontend/src/components/TickerForm.tsx`
- Delete: `frontend/src/components/RunStatus.tsx`
- Delete: `frontend/src/components/RunStatus.test.tsx`
- Delete: `frontend/src/components/SubagentCards.tsx`
- Delete: `frontend/src/components/SubagentCards.test.tsx`
- Delete: `frontend/src/components/ApprovalPanel.tsx`
- Delete: `frontend/src/components/MemoResult.tsx`

**Interfaces:**
- Consumes: `ChatFeed` (Task 3), `ChatInput` (Task 2).
- Produces: nothing consumed by a later task — last code task.

- [ ] **Step 1: Delete the superseded files**

```bash
cd frontend
rm src/components/TickerForm.tsx
rm src/components/RunStatus.tsx src/components/RunStatus.test.tsx
rm src/components/SubagentCards.tsx src/components/SubagentCards.test.tsx
rm src/components/ApprovalPanel.tsx
rm src/components/MemoResult.tsx
```

- [ ] **Step 2: Rewrite `frontend/src/App.tsx`**

```tsx
import { useStream } from "@langchain/react";
import { ChatFeed } from "./components/ChatFeed";
import { ChatInput } from "./components/ChatInput";
import type { AnalystDeskState, PublishMemoInterruptValue } from "./types";
import "./App.css";

const API_URL =
  (import.meta.env.VITE_LANGGRAPH_API_URL as string | undefined) ??
  "http://localhost:2024";

function App() {
  const stream = useStream<AnalystDeskState, PublishMemoInterruptValue>({
    apiUrl: API_URL,
    assistantId: "analyst_desk",
  });

  function handleSubmit(text: string) {
    void stream.submit({ messages: [{ role: "user", content: text }] });
  }

  function handleApprove() {
    void stream.respond({ decisions: [{ type: "approve" }] });
  }

  function handleReject(message: string) {
    void stream.respond({ decisions: [{ type: "reject", message }] });
  }

  return (
    <main className="app">
      <h1>Analyst Desk</h1>
      <p className="intro">
        Ask the lead agent to research a company — it delegates to three
        subagents and pauses for your approval before publishing a memo.
      </p>
      <ChatFeed
        messages={stream.messages}
        toolCalls={stream.toolCalls}
        error={stream.error}
        onApprove={handleApprove}
        onReject={handleReject}
      />
      <ChatInput
        onSubmit={handleSubmit}
        disabled={stream.isLoading || Boolean(stream.interrupt)}
      />
    </main>
  );
}

export default App;
```

- [ ] **Step 3: Rewrite `frontend/src/App.css`**

```css
:root {
  --accent: #3b82f6;
  --success: #22c55e;
  --danger: #ef4444;
  --muted: #888;
  --border: #333;
  --surface: #1e1e22;
}

@keyframes pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.35;
  }
}

.app {
  max-width: 720px;
  margin: 0 auto;
  padding: 2rem 1rem;
  font-family: system-ui, sans-serif;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.intro {
  color: var(--muted);
  margin: -0.5rem 0 0.5rem;
  max-width: 42rem;
}

.btn {
  padding: 0.5rem 1rem;
  border-radius: 6px;
  border: 1px solid transparent;
  font-weight: 600;
  cursor: pointer;
}

.btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.btn-primary {
  background: var(--accent);
  color: white;
}

.btn-secondary {
  background: transparent;
  border-color: var(--danger);
  color: var(--danger);
}

.btn-ghost {
  background: transparent;
  border-color: var(--border);
  color: inherit;
}

.chat-feed {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.chat-message {
  padding: 0.6rem 0.9rem;
  border-radius: 10px;
  max-width: 85%;
}

.chat-message-user {
  align-self: flex-end;
  background: var(--accent);
  color: white;
}

.chat-message-assistant {
  align-self: flex-start;
  background: var(--surface);
  border: 1px solid var(--border);
}

.chat-input {
  display: flex;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

.chat-input input {
  flex: 1;
  padding: 0.6rem 0.75rem;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: inherit;
}

.card {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 0.75rem 1rem;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 1rem;
  font-weight: 600;
  margin: 0 0 0.4rem;
}

.glyph {
  color: var(--muted);
}

.todo-card .todo-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.todo {
  display: flex;
  align-items: baseline;
  gap: 0.6rem;
  padding: 0.2rem 0;
}

.todo-glyph {
  min-width: 1.2rem;
  text-align: center;
  color: var(--muted);
}

.todo-in_progress .todo-glyph {
  color: var(--accent);
  animation: pulse 1.4s ease-in-out infinite;
}

.todo-completed .todo-glyph {
  color: var(--success);
}

.todo-completed .todo-content {
  color: var(--muted);
  text-decoration: line-through;
}

.delegation-card.delegation-running {
  border-color: var(--accent);
}

.delegation-running .glyph {
  color: var(--accent);
  animation: pulse 1.4s ease-in-out infinite;
}

.delegation-card.delegation-finished .glyph {
  color: var(--success);
}

.delegation-card.delegation-error {
  border-color: var(--danger);
}

.delegation-error .glyph {
  color: var(--danger);
}

.delegation-finding {
  margin: 0;
  color: var(--muted);
  font-size: 0.9rem;
}

.file-card {
  color: var(--muted);
  font-size: 0.85rem;
  margin: 0;
}

.file-card code {
  font-family: ui-monospace, monospace;
}

.memo-card {
  border-color: var(--border);
}

.memo-card-pending {
  border-color: var(--accent);
}

.memo-preview {
  white-space: pre-wrap;
  font-family: ui-monospace, monospace;
  font-size: 0.85rem;
}

.approval-actions {
  display: flex;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

.reject-form textarea {
  width: 100%;
  min-height: 4rem;
  margin-top: 0.5rem;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: inherit;
  padding: 0.5rem;
}

.error-card {
  border: 1px solid var(--danger);
  border-radius: 8px;
  padding: 0.75rem 1rem;
  color: var(--danger);
  font-family: ui-monospace, monospace;
  font-size: 0.85rem;
  white-space: pre-wrap;
}

.empty {
  color: var(--muted);
  font-style: italic;
}
```

- [ ] **Step 4: Type-check, test, and build**

Run: `cd frontend && npx tsc -b --noEmit && npm test && npm run build`
Expected: type-check clean; all tests pass (the `TodoList` tests still exist and pass — `TodoList.tsx` itself wasn't removed, only wrapped by `TodoCard`); build succeeds.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/App.tsx frontend/src/App.css
git add -u frontend/src/components
git commit -m "feat: rewire App.tsx to the chat feed, remove dashboard components"
```

---

### Task 5: Manual live verification and README update

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: nothing new.
- Produces: nothing — last task.

- [ ] **Step 1: Manually verify the full stack end to end**

With `OPENAI_API_KEY` set in `Fin-DA/.env`:

Run: `cd /Users/suraj/Projects/Talks/Fin-DA && langgraph dev` (terminal 1)
Run: `cd /Users/suraj/Projects/Talks/Fin-DA/frontend && npm run dev` (terminal 2)

Open the printed Vite URL. Type "Research COST and write an investment memo." into the chat input and send. Expected, in order: your message bubble appears; a Plan card appears and its checklist updates as the run progresses (only one Plan card, not one per `write_todos` call); three delegation cards appear, each showing a status glyph then the subagent's finding text once done; a memo card appears with Approve/Reject. Click Reject, type feedback, submit — expected: the panel disappears while the lead retries, a new (or updated) Plan/delegation state may appear, then the memo card reappears. Click Approve — expected: the memo card becomes the static "Memo published" state.

- [ ] **Step 2: Update `README.md`'s "Run the frontend" section**

Replace the existing usage description (the "Pick a ticker, submit" paragraph) with:

```markdown
With `langgraph dev` running in another terminal, open the printed Vite
URL (typically `http://localhost:5173`). Type a request like "Research
COST and write an investment memo." into the chat box and send — watch
the plan, subagent delegations, and the approval card appear as chat
cards in order. Approve or reject the memo when prompted.
```

- [ ] **Step 3: Update `README.md`'s "Demo script" section**

Replace step 2 and step 4 (which reference "Submit `COST`" via a ticker picker) with:

```markdown
2. Type "Research COST and write an investment memo." — watch the plan
   card populate, the fan-out to all three subagents render as
   delegation cards, then the pause at the memo approval card. Approve
   it, watch the memo finish.
```

and

```markdown
4. Type "Research COST and write an investment memo." again. At the
   memo approval card, reject with feedback, e.g. "hedge the stance
   more." Watch the lead retry and re-request approval.
```

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs: update demo script and frontend instructions for the chat interface"
```
