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
