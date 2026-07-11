import { describe, expect, it } from "vitest";
import { deriveRunStatus } from "./RunStatus";

describe("deriveRunStatus", () => {
  it("is idle when nothing has happened yet", () => {
    expect(deriveRunStatus(false, false, false, 0, 0)).toBe("idle");
  });

  it("is planning while loading with no todos yet", () => {
    expect(deriveRunStatus(true, false, false, 0, 1)).toBe("planning");
  });

  it("is running while loading with todos in progress", () => {
    expect(deriveRunStatus(true, false, false, 3, 1)).toBe("running");
  });

  it("is waiting_for_approval when an interrupt is pending", () => {
    expect(deriveRunStatus(false, true, false, 3, 4)).toBe("waiting_for_approval");
  });

  it("is error when the stream reports an error, even with messages present", () => {
    expect(deriveRunStatus(false, false, true, 0, 1)).toBe("error");
  });

  it("prefers waiting_for_approval over error if both are somehow set", () => {
    expect(deriveRunStatus(false, true, true, 3, 4)).toBe("waiting_for_approval");
  });

  it("is done when loading has finished with messages and no error", () => {
    expect(deriveRunStatus(false, false, false, 3, 4)).toBe("done");
  });
});
