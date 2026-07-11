import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TodoList } from "./TodoList";

describe("TodoList", () => {
  it("renders a message when there are no todos", () => {
    render(<TodoList todos={[]} />);
    expect(screen.getByText("No plan yet.")).toBeTruthy();
  });

  it("renders each todo with its content and status", () => {
    render(
      <TodoList
        todos={[
          { content: "Delegate to filings-analyst", status: "completed" },
          { content: "Delegate to news-analyst", status: "in_progress" },
          { content: "Synthesize memo", status: "pending" },
        ]}
      />,
    );

    expect(screen.getByText("Delegate to filings-analyst")).toBeTruthy();
    expect(screen.getByText("done")).toBeTruthy();
    expect(screen.getByText("in progress")).toBeTruthy();
    expect(screen.getByText("pending")).toBeTruthy();
  });
});
