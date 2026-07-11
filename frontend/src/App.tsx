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
