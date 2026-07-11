export interface Todo {
  content: string;
  status: "pending" | "in_progress" | "completed";
}

export interface AnalystDeskState {
  todos?: Todo[];
  messages?: Array<{ role: string; content: string }>;
}

export interface PublishMemoActionRequest {
  name: string;
  args: {
    ticker: string;
    memo_markdown: string;
  };
}

export interface PublishMemoInterruptValue {
  action_requests: PublishMemoActionRequest[];
}
