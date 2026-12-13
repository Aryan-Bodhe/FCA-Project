import { describe, expect, it } from "vitest";

import type { Trace } from "../api/types";
import { createStepper } from "../stepping/stateAt";
import { ancestors, bottomNode, buildAdjacency, descendants, reducedLabels, topNode } from "./graph";

import { traces } from "../test/fixtures";

const trace = traces.nextClosure;
const closeByOne = traces.closeByOne;
const inClose = traces.inClose;
const tiny = traces.tiny;

function finished(t: Trace) {
  const stepper = createStepper(t);
  const state = stepper.finalState();
  return { state, adjacency: buildAdjacency(state), meta: t.meta };
}

describe("adjacency", () => {
  it("is consistent in both directions", () => {
    const { state, adjacency } = finished(trace);
    for (const [parent, children] of adjacency.children) {
      for (const child of children) {
        expect(adjacency.parents.get(child)).toContain(parent);
      }
    }
    expect(state.nodes.size).toBe(6);
  });

  it("finds the top and bottom concepts", () => {
    const { state, adjacency, meta } = finished(trace);
    const top = topNode(state, adjacency)!;
    const bottom = bottomNode(state, adjacency)!;

    expect(state.nodes.get(top)!.extent.length).toBe(meta.objects.length);
    expect(state.nodes.get(bottom)!.extent.length).toBe(0);
    expect(state.nodes.get(bottom)!.intent.length).toBe(meta.attributes.length);
  });

  it("walks up and down", () => {
    const { state, adjacency } = finished(trace);
    const top = topNode(state, adjacency)!;
    const bottom = bottomNode(state, adjacency)!;

    expect(descendants(adjacency, top).size).toBe(state.nodes.size);
    expect(ancestors(adjacency, bottom).size).toBe(state.nodes.size);
    expect(descendants(adjacency, bottom)).toEqual(new Set([bottom]));
  });
});

describe("reduced labelling of the airlines lattice", () => {
  /**
   * The expected labelling is Figure 1 of
   * papers/Visualising_Computational_Intelligence_Through_Con.pdf, which uses
   * exactly this context.
   */
  it("writes each attribute and each object exactly once", () => {
    const { state, adjacency, meta } = finished(trace);
    const { attributesAt, objectsAt } = reducedLabels(state, adjacency, meta);

    const attributes = [...attributesAt.values()].flat();
    const objects = [...objectsAt.values()].flat();

    expect(attributes.sort()).toEqual([...meta.attributes].sort());
    expect(objects.sort()).toEqual([...meta.objects].sort());
  });

  it("matches the published diagram", () => {
    const { state, adjacency, meta } = finished(trace);
    const { attributesAt, objectsAt } = reducedLabels(state, adjacency, meta);

    const byExtent = new Map<string, number>();
    for (const [id, node] of state.nodes) {
      byExtent.set(
        node.extent.map((i) => meta.objects[i]).sort().join("|"),
        id,
      );
    }
    const at = (...objects: string[]) => byExtent.get(objects.sort().join("|"))!;

    // Top: every airline flies to Asia Pacific; Ansett flies nowhere else.
    const top = at("Air_Canada", "Air_New_Zealand", "Nippon_Airways", "Ansett_Australia", "Austrian_Airlines");
    expect(attributesAt.get(top)).toEqual(["Asia_Pacific"]);
    expect(objectsAt.get(top)).toEqual(["Ansett_Australia"]);

    // Europe and USA arrive together, labelling Air New Zealand and Nippon.
    const four = at("Air_Canada", "Air_New_Zealand", "Nippon_Airways", "Austrian_Airlines");
    expect(attributesAt.get(four)!.sort()).toEqual(["Europe", "USA"]);
    expect(objectsAt.get(four)!.sort()).toEqual(["Air_New_Zealand", "Nippon_Airways"]);

    // Canada and Middle East are shared by Air Canada and Austrian only.
    const two = at("Air_Canada", "Austrian_Airlines");
    expect(attributesAt.get(two)!.sort()).toEqual(["Canada", "Middle_East"]);
    expect(objectsAt.get(two)).toBeUndefined();

    // The two object concepts.
    expect(attributesAt.get(at("Austrian_Airlines"))).toEqual(["Africa"]);
    expect(objectsAt.get(at("Austrian_Airlines"))).toEqual(["Austrian_Airlines"]);
    expect(attributesAt.get(at("Air_Canada"))!.sort()).toEqual([
      "Carribean",
      "Latin_America",
      "Mexico",
    ]);
    expect(objectsAt.get(at("Air_Canada"))).toEqual(["Air_Canada"]);

    // Bottom carries nothing of its own.
    const bottom = bottomNode(state, adjacency)!;
    expect(attributesAt.get(bottom)).toBeUndefined();
    expect(objectsAt.get(bottom)).toBeUndefined();
  });

  it("is the same whichever algorithm produced the trace", () => {
    const labelSets = [trace, closeByOne, inClose].map((t) => {
      const { state, adjacency, meta } = finished(t);
      const { attributesAt, objectsAt } = reducedLabels(state, adjacency, meta);
      // Key by extent so differing node ids do not matter.
      return new Map(
        [...state.nodes].map(([id, node]) => [
          node.extent.join(","),
          [
            (attributesAt.get(id) ?? []).sort().join("/"),
            (objectsAt.get(id) ?? []).sort().join("/"),
          ].join(" | "),
        ]),
      );
    });

    expect(labelSets[1]).toEqual(labelSets[0]);
    expect(labelSets[2]).toEqual(labelSets[0]);
  });
});

describe("partial diagrams", () => {
  it("labels a half-built lattice without crashing", () => {
    const stepper = createStepper(tiny);
    for (let k = 0; k <= stepper.lastIndex; k++) {
      const state = stepper.stateAt(k);
      const adjacency = buildAdjacency(state);
      const labels = reducedLabels(state, adjacency, tiny.meta);
      // Never label something a node does not have.
      for (const [id, attributes] of labels.attributesAt) {
        const intent = new Set(
          state.nodes.get(id)!.intent.map((i) => tiny.meta.attributes[i]),
        );
        for (const attribute of attributes) expect(intent.has(attribute)).toBe(true);
      }
    }
  });
});
