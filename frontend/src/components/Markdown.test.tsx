import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Markdown } from "./Markdown";

describe("Markdown", () => {
  it("renders a heading as an actual heading element, not literal '#' text", () => {
    render(<Markdown content="## Summary" />);
    expect(screen.getByRole("heading", { name: "Summary" })).toBeTruthy();
    expect(screen.queryByText("## Summary")).toBeNull();
  });

  it("renders bold text without literal '**' characters", () => {
    render(<Markdown content="**Demo output for illustration only**" />);
    expect(screen.getByText("Demo output for illustration only")).toBeTruthy();
    expect(screen.queryByText(/\*\*/)).toBeNull();
  });
});
