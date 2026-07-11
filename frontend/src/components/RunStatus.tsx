export type RunStatusValue =
  | "idle"
  | "planning"
  | "running"
  | "waiting_for_approval"
  | "done"
  | "error";

const LABELS: Record<RunStatusValue, string> = {
  idle: "Idle",
  planning: "Planning",
  running: "Running",
  waiting_for_approval: "Waiting for approval",
  done: "Done",
  error: "Run failed",
};

const ACTIVE_STATUSES: RunStatusValue[] = ["planning", "running", "waiting_for_approval"];

export function deriveRunStatus(
  isLoading: boolean,
  hasInterrupt: boolean,
  hasError: boolean,
  todoCount: number,
  messageCount: number,
): RunStatusValue {
  if (hasInterrupt) return "waiting_for_approval";
  if (hasError) return "error";
  if (isLoading) return todoCount > 0 ? "running" : "planning";
  if (messageCount > 0) return "done";
  return "idle";
}

export function RunStatus({ status }: { status: RunStatusValue }) {
  if (status === "idle") return null;

  const isActive = ACTIVE_STATUSES.includes(status);

  return (
    <p className={`run-status run-status-${status}`}>
      {isActive && (
        <span className="status-dot" aria-hidden="true">
          ●
        </span>
      )}
      {status === "done" && (
        <span className="status-check" aria-hidden="true">
          ✓
        </span>
      )}
      {status === "error" && (
        <span className="status-error-glyph" aria-hidden="true">
          ✗
        </span>
      )}
      {LABELS[status]}
    </p>
  );
}
