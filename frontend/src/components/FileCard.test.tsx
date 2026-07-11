import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { AssembledToolCall } from "@langchain/react";
import { FileCard } from "./FileCard";

function makeCall(name: string, filePath: string): AssembledToolCall {
  return {
    name,
    callId: "1",
    id: "1",
    namespace: [],
    input: { file_path: filePath },
    args: { file_path: filePath },
    output: null,
    status: "finished",
    error: undefined,
  };
}

describe("FileCard", () => {
  it("labels a write_file call as 'wrote'", () => {
    render(<FileCard toolCall={makeCall("write_file", "/findings/filings.md")} />);
    expect(screen.getByText("/findings/filings.md")).toBeTruthy();
    expect(screen.getByText(/wrote/)).toBeTruthy();
  });

  it("labels a read_file call as 'read'", () => {
    render(<FileCard toolCall={makeCall("read_file", "/findings/news.md")} />);
    expect(screen.getByText(/read/)).toBeTruthy();
  });
});
