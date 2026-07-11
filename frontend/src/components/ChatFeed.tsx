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
