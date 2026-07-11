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
  const stream = useStream<AnalystDeskState, PublishMemoInterruptValue>({
    apiUrl: API_URL,
    assistantId: "analyst_desk",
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
