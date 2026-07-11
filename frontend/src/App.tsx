import { useState } from "react";
import { useStream } from "@langchain/react";
import { ChatFeed } from "./components/ChatFeed";
import { ChatInput } from "./components/ChatInput";
import type { AnalystDeskState, PublishMemoInterruptValue } from "./types";
import "./App.css";

const API_URL =
  (import.meta.env.VITE_LANGGRAPH_API_URL as string | undefined) ??
  "http://localhost:2024";

function App() {
  // Controlled threadId (rather than letting useStream auto-generate one)
  // so "New chat" can force a completely fresh thread on demand — the
  // escape hatch for when a run's connection drops mid-flight (server
  // restart, rate limit, etc.) and stream.isLoading never gets reset back
  // to false, leaving the input stuck disabled with no way to recover
  // short of a full page reload.
  const [threadId, setThreadId] = useState<string | null>(null);

  const stream = useStream<AnalystDeskState, PublishMemoInterruptValue>({
    apiUrl: API_URL,
    assistantId: "analyst_desk",
    threadId: threadId ?? undefined,
    onThreadId: setThreadId,
  });

  // stream.submit()/respond() reject on connection failure (e.g. the
  // langgraph dev server isn't running) — left unhandled, that's a silent
  // no-op: nothing in the UI reflects it, so it looks like the app just
  // didn't respond to input at all. Surface it the same way as a mid-run
  // error.
  const [connectionError, setConnectionError] = useState<unknown>(undefined);

  function handleSubmit(text: string) {
    setConnectionError(undefined);
    stream
      .submit({ messages: [{ role: "user", content: text }] })
      .catch((error: unknown) => setConnectionError(error));
  }

  function handleApprove() {
    stream.respond({ decisions: [{ type: "approve" }] }).catch((error: unknown) => setConnectionError(error));
  }

  function handleReject(message: string) {
    stream
      .respond({ decisions: [{ type: "reject", message }] })
      .catch((error: unknown) => setConnectionError(error));
  }

  function handleNewChat() {
    setThreadId(null);
    setConnectionError(undefined);
  }

  return (
    <main className="app">
      <div className="header-row">
        <div>
          <h1>Analyst Desk</h1>
          <p className="intro">
            Ask the lead agent to research a company — it delegates to three
            subagents and pauses for your approval before publishing a memo.
          </p>
        </div>
        <button type="button" className="btn btn-ghost" onClick={handleNewChat}>
          New chat
        </button>
      </div>
      <ChatFeed
        messages={stream.messages}
        toolCalls={stream.toolCalls}
        error={stream.error ?? connectionError}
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
