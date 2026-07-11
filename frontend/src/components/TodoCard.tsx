import { TodoList } from "./TodoList";
import type { Todo } from "../types";

export function TodoCard({ todos }: { todos: Todo[] }) {
  return (
    <div className="card todo-card">
      <h3 className="card-title">Plan</h3>
      <TodoList todos={todos} />
    </div>
  );
}
