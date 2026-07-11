import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SubagentCards } from "./SubagentCards";

describe("SubagentCards", () => {
  it("renders a message when there are no subagents", () => {
    render(<SubagentCards subagents={[]} />);
    expect(screen.getByText("No subagents delegated yet.")).toBeTruthy();
  });

  it("renders a card per subagent with its status", () => {
    render(
      <SubagentCards
        subagents={[
          { name: "filings-analyst", status: "complete" },
          { name: "news-analyst", status: "running" },
          { name: "financials-analyst", status: "error" },
        ]}
      />,
    );

    expect(screen.getByText("filings-analyst")).toBeTruthy();
    expect(screen.getByText("news-analyst")).toBeTruthy();
    expect(screen.getByText("financials-analyst")).toBeTruthy();
    expect(screen.getByText("done")).toBeTruthy();
    expect(screen.getByText("running")).toBeTruthy();
    expect(screen.getByText("error")).toBeTruthy();
  });
});
