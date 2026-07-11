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
