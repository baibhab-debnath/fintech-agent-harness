import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { AssembledToolCall } from "@langchain/react";
import { DelegationCard } from "./DelegationCard";

function makeCall(overrides: Partial<AssembledToolCall>): AssembledToolCall {
  return {
    name: "task",
    callId: "1",
    id: "1",
    namespace: [],
    input: { description: "Research COST", subagent_type: "filings-analyst" },
    args: { description: "Research COST", subagent_type: "filings-analyst" },
    output: null,
    status: "running",
    error: undefined,
    ...overrides,
  };
}

describe("DelegationCard", () => {
  it("shows the subagent name while running, with no finding yet", () => {
    render(<DelegationCard toolCall={makeCall({})} />);
    expect(screen.getByText("filings-analyst")).toBeTruthy();
  });

  it("shows the finding text once finished", () => {
    render(
      <DelegationCard
        toolCall={makeCall({ status: "finished", output: "Costco is a warehouse retailer." })}
      />,
    );
    expect(screen.getByText("Costco is a warehouse retailer.")).toBeTruthy();
  });
});
