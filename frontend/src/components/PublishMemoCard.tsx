import { useState } from "react";
import type { AssembledToolCall } from "@langchain/react";
import type { PublishMemoArgs } from "../types";
import { Markdown } from "./Markdown";

interface PublishMemoCardProps {
  toolCall: AssembledToolCall;
  onApprove: () => void;
  onReject: (message: string) => void;
}

export function PublishMemoCard({ toolCall, onApprove, onReject }: PublishMemoCardProps) {
  const [rejecting, setRejecting] = useState(false);
  const [feedback, setFeedback] = useState("");
  const args = toolCall.args as PublishMemoArgs;

  if (toolCall.status === "finished") {
    return (
      <div className="card memo-card">
        <h3 className="card-title">Memo published — {args.ticker}</h3>
        <Markdown content={args.memo_markdown} />
      </div>
    );
  }

  return (
    <div className="card memo-card memo-card-pending">
      <h3 className="card-title">Approve memo for {args.ticker}?</h3>
      <Markdown content={args.memo_markdown} />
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
