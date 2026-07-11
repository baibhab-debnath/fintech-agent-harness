import { describe, expect, it } from "vitest";
import type { AssembledToolCall } from "@langchain/react";
import { visibleToolCalls } from "./ChatFeed";

function makeCall(name: string, callId: string, namespace: string[] = []): AssembledToolCall {
  return {
    name,
    callId,
    id: callId,
    namespace,
    input: {},
    args: {},
    output: null,
    status: "finished",
    error: undefined,
  };
}

describe("visibleToolCalls", () => {
  it("keeps only the last write_todos call, preserving overall order", () => {
    const calls = [
      makeCall("write_todos", "1"),
      makeCall("task", "2"),
      makeCall("write_todos", "3"),
      makeCall("publish_memo", "4"),
    ];

    const result = visibleToolCalls(calls);

    expect(result.map((call) => call.callId)).toEqual(["2", "3", "4"]);
  });

  it("keeps all non-deduped calls untouched", () => {
    const calls = [makeCall("task", "1"), makeCall("write_file", "2")];
    expect(visibleToolCalls(calls)).toEqual(calls);
  });

  it("keeps only the last publish_memo call — a reject sends the lead back to retry it, and the stale rejected card must not stick around next to the live one", () => {
    const calls = [
      makeCall("task", "1"),
      makeCall("publish_memo", "2"),
      makeCall("save_house_preference", "3"),
      makeCall("publish_memo", "4"),
    ];

    const result = visibleToolCalls(calls);

    expect(result.map((call) => call.callId)).toEqual(["1", "3", "4"]);
  });

  it("returns an empty array unchanged", () => {
    expect(visibleToolCalls([])).toEqual([]);
  });

  it("excludes tool calls made inside a subagent's own namespace", () => {
    const rootTask = makeCall("task", "1");
    const subagentRead = makeCall("read_filing", "2", ["tools:1"]);
    const rootPublish = makeCall("publish_memo", "3");

    const result = visibleToolCalls([rootTask, subagentRead, rootPublish]);

    expect(result.map((call) => call.callId)).toEqual(["1", "3"]);
  });
});
