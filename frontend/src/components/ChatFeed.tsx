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

// Tools the lead can legitimately call more than once for the same
// underlying thing — only the latest call should render. write_todos is
// updated repeatedly as the plan progresses; publish_memo is called again
// on every reject-and-retry. Without this, a rejected publish_memo call
// (whose status likely never resolves to "finished", since the tool never
// actually ran) would leave a stale approval card sitting next to the
// live one.
const LATEST_ONLY_TOOLS = new Set(["write_todos", "publish_memo"]);

export function visibleToolCalls(toolCalls: AssembledToolCall[]): AssembledToolCall[] {
  // stream.toolCalls includes tool calls made inside subagents' own
  // namespaces too, despite the SDK describing it as "root-namespace" —
  // filter to namespace: [] (root) ourselves so a subagent's internal
  // tools (read_filing, compute_ratios, ...) don't leak into the feed.
  const rootCalls = toolCalls.filter((call) => call.namespace.length === 0);

  const lastIndexByName = new Map<string, number>();
  rootCalls.forEach((call, index) => {
    if (LATEST_ONLY_TOOLS.has(call.name)) {
      lastIndexByName.set(call.name, index);
    }
  });

  return rootCalls.filter((call, index) => {
    if (!LATEST_ONLY_TOOLS.has(call.name)) return true;
    return index === lastIndexByName.get(call.name);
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
