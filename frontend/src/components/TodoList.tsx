import type { Todo } from "../types";

const STATUS_LABEL: Record<Todo["status"], string> = {
  pending: "pending",
  in_progress: "in progress",
  completed: "done",
};

export function TodoList({ todos }: { todos: Todo[] }) {
  if (todos.length === 0) {
    return <p className="empty">No plan yet.</p>;
  }

  return (
    <ul className="todo-list">
      {todos.map((todo, index) => (
        <li key={index} className={`todo todo-${todo.status}`}>
          <span className="todo-status">{STATUS_LABEL[todo.status]}</span>
          <span className="todo-content">{todo.content}</span>
        </li>
      ))}
    </ul>
  );
}
