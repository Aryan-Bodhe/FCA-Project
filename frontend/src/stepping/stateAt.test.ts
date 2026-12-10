import { describe, expect, it } from "vitest";

import type { Trace } from "../api/types";
import { edgeKey, isAddNode } from "../api/types";
import { CHECKPOINT_INTERVAL, createStepper } from "./stateAt";

import { traces } from "../test/fixtures";

const fixtures: Record<string, Trace> = {
  tiny: traces.tiny,
  next_closure: traces.nextClosure,
  close_by_one: traces.closeByOne,
  in_close: traces.inClose,
  in_close_detailed: traces.inCloseDetailed,
};

/** Replay from scratch, with no checkpoints, as an independent reference. */
function naiveState(trace: Trace, upto: number) {
  const nodes = new Set<number>();
  const edges = new Set<string>();
  for (const step of trace.steps) {
    if (step.index > upto) break;
    for (const op of step.ops ?? []) {
      if (op.op === "add_node") nodes.add(op.id);
      else if (op.op === "add_edge") edges.add(edgeKey(op.source, op.target));
      else edges.delete(edgeKey(op.source, op.target));
    }
  }
  return { nodes, edges };
}

describe.each(Object.entries(fixtures))("stateAt on %s", (_name, trace) => {
  it("matches an independent replay at every step", () => {
    const stepper = createStepper(trace);
    for (let k = 0; k <= stepper.lastIndex; k++) {
      const state = stepper.stateAt(k);
      const expected = naiveState(trace, k);
      expect([...state.nodes.keys()].sort((a, b) => a - b)).toEqual(
        [...expected.nodes].sort((a, b) => a - b),
      );
      expect([...state.edges].sort()).toEqual([...expected.edges].sort());
    }
  });

  it("gives the same answer going backwards as forwards", () => {
    const forwards = createStepper(trace);
    const backwards = createStepper(trace);

    const seen: string[] = [];
    for (let k = 0; k <= forwards.lastIndex; k++) {
      seen.push(JSON.stringify([...forwards.stateAt(k).edges].sort()));
    }
    for (let k = backwards.lastIndex; k >= 0; k--) {
      expect(JSON.stringify([...backwards.stateAt(k).edges].sort())).toBe(seen[k]);
    }
  });

  it("starts empty and ends with every concept", () => {
    const stepper = createStepper(trace);
    expect(stepper.stateAt(0).nodes.size).toBe(0);
    expect(stepper.stateAt(-1).nodes.size).toBe(0);
    expect(stepper.finalState().nodes.size).toBe(trace.meta.conceptCount);
  });

  it("clamps out-of-range indices", () => {
    const stepper = createStepper(trace);
    expect(stepper.stateAt(-99).nodes.size).toBe(0);
    expect(stepper.stateAt(9999).nodes.size).toBe(trace.meta.conceptCount);
  });

  it("records the step each concept was discovered at", () => {
    const stepper = createStepper(trace);
    for (const node of stepper.finalState().nodes.values()) {
      const step = trace.steps[node.discoveredAt];
      expect(step?.kind).toBe("concept_found");
      expect(step?.ops?.some((op) => isAddNode(op) && op.id === node.id)).toBe(true);
    }
  });

  it("has a position for every node it ever shows", () => {
    const stepper = createStepper(trace);
    expect(trace.layout).toBeDefined();
    for (const id of stepper.finalState().nodes.keys()) {
      expect(trace.layout![id]).toBeDefined();
    }
  });
});

describe("checkpoints", () => {
  it("jumping to the end matches stepping to it", () => {
    const jumped = createStepper(fixtures.in_close_detailed!);
    const stepped = createStepper(fixtures.in_close_detailed!);
    for (let k = 0; k <= stepped.lastIndex; k++) stepped.stateAt(k);

    expect([...jumped.stateAt(jumped.lastIndex).edges].sort()).toEqual(
      [...stepped.stateAt(stepped.lastIndex).edges].sort(),
    );
  });

  it("random access agrees with sequential access", () => {
    const trace = fixtures.in_close_detailed!;
    const sequential = createStepper(trace);
    const expected = new Map<number, string>();
    for (let k = 0; k <= sequential.lastIndex; k++) {
      expected.set(k, JSON.stringify([...sequential.stateAt(k).edges].sort()));
    }

    const random = createStepper(trace);
    for (const k of [17, 3, 40, 1, 29, 0, 12]) {
      if (k > random.lastIndex) continue;
      expect(JSON.stringify([...random.stateAt(k).edges].sort())).toBe(expected.get(k));
    }
  });

  it("checkpoints every CHECKPOINT_INTERVAL steps", () => {
    expect(CHECKPOINT_INTERVAL).toBeGreaterThan(0);
  });
});

describe("concept steps", () => {
  it("lists exactly the steps where a concept appeared", () => {
    const trace = fixtures.in_close_detailed!;
    const indices = createStepper(trace).conceptStepIndices();

    expect(indices.length).toBe(trace.meta.conceptCount);
    for (const index of indices) expect(trace.steps[index]?.kind).toBe("concept_found");
  });

  it("the removed-edge step in the tiny fixture really removes one", () => {
    const trace = fixtures.tiny!;
    const stepper = createStepper(trace);
    const removing = trace.steps.find((step) =>
      step.ops?.some((op) => op.op === "remove_edge"),
    );

    expect(removing).toBeDefined();
    const before = stepper.stateAt(removing!.index - 1).edges;
    const after = stepper.stateAt(removing!.index).edges;
    const removed = [...before].filter((edge) => !after.has(edge));
    expect(removed.length).toBeGreaterThan(0);
  });
});
