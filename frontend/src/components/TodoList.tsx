import type { Todo } from "../types";

const STATUS_GLYPH: Record<Todo["status"], string> = {
  pending: "○",
  in_progress: "●",
  completed: "✓",
};

export function TodoList({ todos }: { todos: Todo[] }) {
  if (todos.length === 0) {
    return <p className="empty">No plan yet.</p>;
  }

  return (
    <ul className="todo-list">
      {todos.map((todo, index) => (
        <li key={index} className={`todo todo-${todo.status}`}>
          <span className="todo-glyph" aria-hidden="true">
            {STATUS_GLYPH[todo.status]}
          </span>
          <span className="todo-content">{todo.content}</span>
        </li>
      ))}
    </ul>
  );
}
