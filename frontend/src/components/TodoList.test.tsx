import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TodoList } from "./TodoList";

describe("TodoList", () => {
  it("renders a message when there are no todos", () => {
    render(<TodoList todos={[]} />);
    expect(screen.getByText("No plan yet.")).toBeTruthy();
  });

  it("renders each todo with its content and a status glyph", () => {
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
    expect(screen.getByText("Delegate to news-analyst")).toBeTruthy();
    expect(screen.getByText("Synthesize memo")).toBeTruthy();
    expect(screen.getByText("✓")).toBeTruthy();
    expect(screen.getByText("●")).toBeTruthy();
    expect(screen.getByText("○")).toBeTruthy();
  });
});
