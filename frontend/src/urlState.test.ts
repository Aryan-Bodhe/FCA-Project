import { describe, expect, it } from "vitest";

import { initialState, type AppState } from "./state/store";
import { readUrlState, toSearchParams } from "./urlState";

const shared = (patch: Partial<AppState> = {}): AppState => ({ ...initialState, ...patch });

describe("url state", () => {
  it("round-trips a full view", () => {
    const state = shared({
      context: { kind: "dataset", id: "fca_benchmark_20x12" },
      algorithm: "in_close",
      granularity: "detailed",
      layoutMode: "layered",
      nodeDisplay: "labels",
      minSupport: 4,
      stepIndex: 37,
      selectedAttributes: ["attr_000", "attr_003"],
      selectedObjects: null,
    });

    const restored = readUrlState("?" + toSearchParams(state));

    expect(restored).toMatchObject({
      context: { kind: "dataset", id: "fca_benchmark_20x12" },
      algorithm: "in_close",
      granularity: "detailed",
      layoutMode: "layered",
      nodeDisplay: "labels",
      minSupport: 4,
      stepIndex: 37,
      selectedAttributes: ["attr_000", "attr_003"],
    });
    expect(restored.selectedObjects).toBeUndefined();
  });

  it("keeps the default view short", () => {
    expect(toSearchParams(shared())).toBe("dataset=fca_airlines&algorithm=next_closure");
  });

  it("round-trips an upload", () => {
    const state = shared({ context: { kind: "upload", id: "abc123" } });
    expect(readUrlState("?" + toSearchParams(state)).context).toEqual({
      kind: "upload",
      id: "abc123",
    });
  });

  it("handles labels containing commas and spaces", () => {
    const labels = ["has, comma", "has space", "plain"];
    const state = shared({ selectedAttributes: labels });
    expect(readUrlState("?" + toSearchParams(state)).selectedAttributes).toEqual(labels);
  });

  it("ignores rubbish", () => {
    const restored = readUrlState("?algorithm=nope&step=-4&granularity=weird&minSupport=abc");
    expect(restored.algorithm).toBeUndefined();
    expect(restored.granularity).toBeUndefined();
    expect(restored.stepIndex).toBeUndefined();
    expect(restored.minSupport).toBeUndefined();
  });

  it("reads an empty query as nothing set", () => {
    expect(readUrlState("")).toEqual({});
  });
});

describe("algorithm ids in a link", () => {
  /*
   * A link is how someone sends a view to a colleague or pastes it into a
   * report. An id the reader silently drops opens the wrong algorithm with no
   * sign anything went wrong, which is worse than failing. `lcm` was dropped
   * exactly that way.
   */
  it.each(["next_closure", "close_by_one", "in_close", "lcm"])(
    "restores %s",
    (algorithm) => {
      expect(readUrlState(`?algorithm=${algorithm}`).algorithm).toBe(algorithm);
    },
  );

  it("ignores an id it does not know", () => {
    expect(readUrlState("?algorithm=fcbo").algorithm).toBeUndefined();
  });
});
