import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ErrorCard } from "./ErrorCard";

describe("ErrorCard", () => {
  it("renders the error text", () => {
    render(<ErrorCard error={new Error("boom")} />);
    expect(screen.getByText(/boom/)).toBeTruthy();
  });
});
