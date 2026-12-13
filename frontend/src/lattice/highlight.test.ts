/**
 * Pinning a concept dims the labels that are not its own.
 *
 * The rule this pins is the one the canvas relies on: lit labels are exactly
 * the pinned concept's extent and intent -- the same two lists the side panel
 * shows. It is worth a test because it is a claim about reduced labelling, not
 * about the code: attributes read upwards and objects read downwards, so
 * "everything on the highlighted path" would be the wrong set in both
 * directions.
 */
import { describe, expect, it } from "vitest";

import type { Trace } from "../api/types";
import { createStepper } from "../stepping/stateAt";
import {
  ancestors,
  bottomNode,
  buildAdjacency,
  descendants,
  reducedLabels,
  topNode,
} from "./graph";

import { traces } from "../test/fixtures";

/** What the canvas lights up when `pinned` is selected. */
function litLabels(trace: Trace, pinned: number) {
  const state = createStepper(trace).finalState();
  const adjacency = buildAdjacency(state);
  const labels = reducedLabels(state, adjacency, trace.meta);
  const above = ancestors(adjacency, pinned);
  const below = descendants(adjacency, pinned);

  const attributes = new Set<string>();
  for (const [id, names] of labels.attributesAt) {
    if (above.has(id)) names.forEach((n) => attributes.add(n));
  }
  const objects = new Set<string>();
  for (const [id, names] of labels.objectsAt) {
    if (below.has(id)) names.forEach((n) => objects.add(n));
  }
  return { attributes, objects };
}

describe.each(Object.entries(traces))("highlighting in %s", (_name, trace) => {
  const state = createStepper(trace).finalState();

  it("lights exactly the pinned concept's intent and extent", () => {
    for (const [id, node] of state.nodes) {
      const lit = litLabels(trace, id);
      expect([...lit.attributes].sort()).toEqual(
        node.intent.map((i) => trace.meta.attributes[i]).sort(),
      );
      expect([...lit.objects].sort()).toEqual(
        node.extent.map((i) => trace.meta.objects[i]).sort(),
      );
    }
  });

  it("dims something at every concept between the top and the bottom", () => {
    /*
     * Not a ratio, a theorem. A concept that is not the top has a smaller
     * extent than the top, so some object label must be dimmed; one that is
     * not the bottom has a smaller intent than the bottom, so some attribute
     * label must be. If this ever held vacuously the feature would be doing
     * nothing.
     */
    const adjacency = buildAdjacency(state);
    const top = topNode(state, adjacency)!;
    const bottom = bottomNode(state, adjacency)!;
    const middle = [...state.nodes.keys()].filter((id) => id !== top && id !== bottom);
    expect(middle.length).toBeGreaterThan(0);

    for (const id of middle) {
      const lit = litLabels(trace, id);
      expect(lit.objects.size).toBeLessThan(trace.meta.objects.length);
      expect(lit.attributes.size).toBeLessThan(trace.meta.attributes.length);
    }
  });

  it("lights every object at the top concept and every attribute at the bottom", () => {
    const adjacency = buildAdjacency(state);
    const top = topNode(state, adjacency)!;
    expect(litLabels(trace, top).objects.size).toBe(trace.meta.objects.length);

    const bottom = bottomNode(state, adjacency)!;
    expect(litLabels(trace, bottom).attributes.size).toBe(trace.meta.attributes.length);
  });
});
