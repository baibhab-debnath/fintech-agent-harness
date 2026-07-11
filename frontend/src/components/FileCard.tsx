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
