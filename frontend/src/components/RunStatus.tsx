export type RunStatusValue =
  | "idle"
  | "planning"
  | "running"
  | "waiting_for_approval"
  | "done";

const LABELS: Record<RunStatusValue, string> = {
  idle: "Idle",
  planning: "Planning",
  running: "Running",
  waiting_for_approval: "Waiting for approval",
  done: "Done",
};

export function deriveRunStatus(
  isLoading: boolean,
  hasInterrupt: boolean,
  todoCount: number,
  messageCount: number,
): RunStatusValue {
  if (hasInterrupt) return "waiting_for_approval";
  if (isLoading) return todoCount > 0 ? "running" : "planning";
  if (messageCount > 0) return "done";
  return "idle";
}

export function RunStatus({ status }: { status: RunStatusValue }) {
  return <p className="run-status">{LABELS[status]}</p>;
}
