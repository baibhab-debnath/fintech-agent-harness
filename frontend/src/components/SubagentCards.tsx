export interface SubagentSummary {
  name: string;
  status: "running" | "complete" | "error";
  taskInput?: string;
}

const STATUS_LABEL: Record<SubagentSummary["status"], string> = {
  running: "running",
  complete: "done",
  error: "error",
};

export function SubagentCards({ subagents }: { subagents: SubagentSummary[] }) {
  if (subagents.length === 0) {
    return <p className="empty">No subagents delegated yet.</p>;
  }

  return (
    <div className="subagent-cards">
      {subagents.map((subagent) => (
        <div key={subagent.name} className={`subagent-card subagent-${subagent.status}`}>
          <h3>{subagent.name}</h3>
          <p className="subagent-status">{STATUS_LABEL[subagent.status]}</p>
        </div>
      ))}
    </div>
  );
}
