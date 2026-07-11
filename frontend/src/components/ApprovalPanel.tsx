import { useState } from "react";
import type { PublishMemoActionRequest } from "../types";

interface ApprovalPanelProps {
  actionRequest: PublishMemoActionRequest;
  onApprove: () => void;
  onReject: (message: string) => void;
}

export function ApprovalPanel({ actionRequest, onApprove, onReject }: ApprovalPanelProps) {
  const [rejecting, setRejecting] = useState(false);
  const [feedback, setFeedback] = useState("");

  return (
    <div className="approval-panel">
      <h2>Approve memo for {actionRequest.args.ticker}?</h2>
      <pre className="memo-preview">{actionRequest.args.memo_markdown}</pre>
      {rejecting ? (
        <div className="reject-form">
          <textarea
            value={feedback}
            onChange={(event) => setFeedback(event.target.value)}
            placeholder="What should change?"
            autoFocus
          />
          <div className="approval-actions">
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onReject(feedback)}
              disabled={feedback.trim().length === 0}
            >
              Send feedback
            </button>
            <button type="button" className="btn btn-ghost" onClick={() => setRejecting(false)}>
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <div className="approval-actions">
          <button type="button" className="btn btn-primary" onClick={onApprove}>
            Approve
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => setRejecting(true)}>
            Reject
          </button>
        </div>
      )}
    </div>
  );
}
