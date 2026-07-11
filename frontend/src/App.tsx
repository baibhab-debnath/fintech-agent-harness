import { useMemo } from "react";
import { useStream } from "@langchain/react";
import { TickerForm } from "./components/TickerForm";
import { RunStatus, deriveRunStatus } from "./components/RunStatus";
import { TodoList } from "./components/TodoList";
import { SubagentCards, type SubagentSummary } from "./components/SubagentCards";
import { ApprovalPanel } from "./components/ApprovalPanel";
import { MemoResult } from "./components/MemoResult";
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

  const todos = stream.values.todos ?? [];

  const subagents: SubagentSummary[] = useMemo(
    () =>
      Array.from(stream.subagents.values()).map((subagent) => ({
        name: subagent.name,
        status: subagent.status,
        taskInput: subagent.taskInput,
      })),
    [stream.subagents],
  );

  const status = deriveRunStatus(
    stream.isLoading,
    Boolean(stream.interrupt),
    Boolean(stream.error),
    todos.length,
    stream.messages.length,
  );

  const actionRequest = stream.interrupt?.value?.action_requests?.[0];

  const lastMessage = stream.messages[stream.messages.length - 1];
  const memoMarkdown =
    status === "done" &&
    lastMessage?.getType() === "ai" &&
    typeof lastMessage.content === "string"
      ? lastMessage.content
      : undefined;

  function handleSubmit(ticker: string) {
    void stream.submit({
      messages: [
        { role: "user", content: `Research ${ticker} and write an investment memo.` },
      ],
    });
  }

  function handleApprove() {
    void stream.respond({ decisions: [{ type: "approve" }] });
  }

  function handleReject(message: string) {
    void stream.respond({ decisions: [{ type: "reject", message }] });
  }

  const hasProgress = todos.length > 0 || subagents.length > 0;

  return (
    <main className="app">
      <h1>Analyst Desk</h1>
      <p className="intro">
        Pick a ticker — the lead agent researches it, delegates to three
        subagents, and pauses for your approval before publishing a memo.
      </p>
      <TickerForm
        onSubmit={handleSubmit}
        disabled={stream.isLoading || Boolean(stream.interrupt)}
      />
      <RunStatus status={status} />
      {status === "error" && (
        <p className="error-banner">{String(stream.error)}</p>
      )}
      {hasProgress && (
        <>
          <section>
            <h2>Plan</h2>
            <TodoList todos={todos} />
          </section>
          <section>
            <h2>Subagents</h2>
            <SubagentCards subagents={subagents} />
          </section>
        </>
      )}
      {actionRequest && (
        <ApprovalPanel
          actionRequest={actionRequest}
          onApprove={handleApprove}
          onReject={handleReject}
        />
      )}
      {memoMarkdown && <MemoResult memoMarkdown={memoMarkdown} />}
    </main>
  );
}

export default App;
