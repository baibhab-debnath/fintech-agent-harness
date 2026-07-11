export interface SubagentSummary {
  name: string;
  status: "running" | "complete" | "error";
  taskInput?: string;
}

const STATUS_GLYPH: Record<SubagentSummary["status"], string> = {
  running: "●",
  complete: "✓",
  error: "✗",
};

export function SubagentCards({ subagents }: { subagents: SubagentSummary[] }) {
  if (subagents.length === 0) {
    return <p className="empty">No subagents delegated yet.</p>;
  }

  return (
    <div className="subagent-cards">
      {subagents.map((subagent) => (
        <div key={subagent.name} className={`subagent-card subagent-${subagent.status}`}>
          <span className="subagent-glyph" aria-hidden="true">
            {STATUS_GLYPH[subagent.status]}
          </span>
          <h3>{subagent.name}</h3>
        </div>
      ))}
    </div>
  );
}
