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
