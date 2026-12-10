import { describe, expect, it } from "vitest";

import { initialState, reducer, type AppState } from "./store";

const ATTRS = ["a", "b", "c"];
const withState = (patch: Partial<AppState>): AppState => ({ ...initialState, ...patch });

describe("navigation", () => {
  const loaded = withState({ stepCount: 8, stepIndex: 3 });

  it("clamps at both ends", () => {
    expect(reducer(loaded, { type: "step", delta: -99 }).stepIndex).toBe(0);
    expect(reducer(loaded, { type: "step", delta: 99 }).stepIndex).toBe(7);
    expect(reducer(loaded, { type: "goTo", index: 100 }).stepIndex).toBe(7);
    expect(reducer(loaded, { type: "goTo", index: -5 }).stepIndex).toBe(0);
  });

  it("first and last stop playback", () => {
    const playing = withState({ ...loaded, playing: true });
    expect(reducer(playing, { type: "first" })).toMatchObject({ stepIndex: 0, playing: false });
    expect(reducer(playing, { type: "last" })).toMatchObject({ stepIndex: 7, playing: false });
  });

  it("replaying from the end rewinds first", () => {
    const atEnd = withState({ stepCount: 8, stepIndex: 7 });
    expect(reducer(atEnd, { type: "setPlaying", playing: true }).stepIndex).toBe(0);
  });

  it("keeps the position when a new trace is at least as long", () => {
    expect(reducer(loaded, { type: "traceLoaded", stepCount: 20 }).stepIndex).toBe(3);
    expect(reducer(loaded, { type: "traceLoaded", stepCount: 2 }).stepIndex).toBe(1);
  });

  it("skips to the next and previous concept step", () => {
    const indices = [1, 5, 9];
    expect(reducer(withState({ stepCount: 12, stepIndex: 3 }), { type: "nextConcept", indices }).stepIndex).toBe(5);
    expect(reducer(withState({ stepCount: 12, stepIndex: 9 }), { type: "nextConcept", indices }).stepIndex).toBe(11);
    expect(reducer(withState({ stepCount: 12, stepIndex: 6 }), { type: "previousConcept", indices }).stepIndex).toBe(5);
    expect(reducer(withState({ stepCount: 12, stepIndex: 1 }), { type: "previousConcept", indices }).stepIndex).toBe(0);
  });
});

describe("selection", () => {
  it("starts from everything and removes one", () => {
    const next = reducer(initialState, { type: "toggleAttribute", label: "b", all: ATTRS });
    expect(next.selectedAttributes).toEqual(["a", "c"]);
  });

  it("collapses back to null when everything is selected again", () => {
    const removed = reducer(initialState, { type: "toggleAttribute", label: "b", all: ATTRS });
    const restored = reducer(removed, { type: "toggleAttribute", label: "b", all: ATTRS });
    expect(restored.selectedAttributes).toBeNull();
  });

  it("keeps the original order", () => {
    let state = reducer(initialState, { type: "toggleAttribute", label: "a", all: ATTRS });
    state = reducer(state, { type: "toggleAttribute", label: "a", all: ATTRS });
    expect(state.selectedAttributes).toBeNull();

    state = reducer(initialState, { type: "setAttributes", labels: ["c"] });
    state = reducer(state, { type: "toggleAttribute", label: "a", all: ATTRS });
    expect(state.selectedAttributes).toEqual(["a", "c"]);
  });

  it("changing the selection rewinds, because the lattice is different", () => {
    const viewing = withState({ stepCount: 9, stepIndex: 5, pinnedNode: 2, playing: true });
    const next = reducer(viewing, { type: "toggleAttribute", label: "b", all: ATTRS });
    expect(next).toMatchObject({ stepIndex: 0, pinnedNode: null, playing: false });
  });

  it("never goes below zero support", () => {
    expect(reducer(initialState, { type: "setMinSupport", value: -4 }).minSupport).toBe(0);
  });
});

describe("switching what is drawn", () => {
  it("changing context clears the selection and the view", () => {
    const busy = withState({
      selectedAttributes: ["a"],
      selectedObjects: ["g"],
      minSupport: 3,
      stepIndex: 4,
      pinnedNode: 1,
    });
    const next = reducer(busy, { type: "setContext", context: { kind: "upload", id: "x" } });

    expect(next).toMatchObject({
      selectedAttributes: null,
      selectedObjects: null,
      minSupport: 0,
      stepIndex: 0,
      pinnedNode: null,
    });
  });

  it("changing algorithm keeps the selection but rewinds", () => {
    const busy = withState({ selectedAttributes: ["a"], stepIndex: 6 });
    const next = reducer(busy, { type: "setAlgorithm", algorithm: "in_close" });

    expect(next.selectedAttributes).toEqual(["a"]);
    expect(next.stepIndex).toBe(0);
  });

  it("changing layout mode does not rewind", () => {
    const busy = withState({ stepCount: 9, stepIndex: 6 });
    expect(reducer(busy, { type: "setLayoutMode", layoutMode: "layered" }).stepIndex).toBe(6);
  });
});
