export interface Todo {
  content: string;
  status: "pending" | "in_progress" | "completed";
}

export interface AnalystDeskState {
  todos?: Todo[];
  messages?: Array<{ role: string; content: string }>;
}

export interface PublishMemoArgs {
  ticker: string;
  memo_markdown: string;
}

export interface PublishMemoActionRequest {
  name: string;
  args: PublishMemoArgs;
}

export interface PublishMemoInterruptValue {
  action_requests: PublishMemoActionRequest[];
}

export interface TaskToolArgs {
  description: string;
  subagent_type: string;
}

export interface FileToolArgs {
  file_path: string;
  content?: string;
}

export interface WriteTodosArgs {
  todos: Todo[];
}
