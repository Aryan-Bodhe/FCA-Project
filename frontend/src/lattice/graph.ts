/**
 * Reading structure out of a replayed graph state.
 *
 * `stateAt` gives nodes and a set of edges; everything the UI wants to say
 * about a concept -- who is above it, what to label it with, which rows of the
 * cross-table it covers -- is derived here, so the components stay about
 * presentation.
 */
import type { Meta, NodeId } from "../api/types";
import { parseEdgeKey } from "../api/types";
import type { GraphState } from "../stepping/stateAt";

export interface Adjacency {
  /** Direct superconcepts (larger extent), ascending. */
  readonly parents: ReadonlyMap<NodeId, NodeId[]>;
  /** Direct subconcepts (smaller extent), ascending. */
  readonly children: ReadonlyMap<NodeId, NodeId[]>;
}

export function buildAdjacency(state: GraphState): Adjacency {
  const parents = new Map<NodeId, NodeId[]>();
  const children = new Map<NodeId, NodeId[]>();
  for (const id of state.nodes.keys()) {
    parents.set(id, []);
    children.set(id, []);
  }
  for (const key of state.edges) {
    const [parent, child] = parseEdgeKey(key);
    children.get(parent)?.push(child);
    parents.get(child)?.push(parent);
  }
  for (const list of parents.values()) list.sort((a, b) => a - b);
  for (const list of children.values()) list.sort((a, b) => a - b);
  return { parents, children };
}

/** The top concept: the one with no parents and the largest extent. */
export function topNode(state: GraphState, adjacency: Adjacency): NodeId | undefined {
  let best: NodeId | undefined;
  let bestSize = -1;
  for (const [id, node] of state.nodes) {
    if ((adjacency.parents.get(id)?.length ?? 0) === 0 && node.extent.length > bestSize) {
      best = id;
      bestSize = node.extent.length;
    }
  }
  return best;
}

/** The bottom concept: no children, smallest extent. */
export function bottomNode(state: GraphState, adjacency: Adjacency): NodeId | undefined {
  let best: NodeId | undefined;
  let bestSize = Number.POSITIVE_INFINITY;
  for (const [id, node] of state.nodes) {
    if ((adjacency.children.get(id)?.length ?? 0) === 0 && node.extent.length < bestSize) {
      best = id;
      bestSize = node.extent.length;
    }
  }
  return best;
}

export interface ReducedLabels {
  /** Attributes written above a node: those entering the intent here. */
  readonly attributesAt: ReadonlyMap<NodeId, string[]>;
  /** Objects written below a node: those leaving the extent here. */
  readonly objectsAt: ReadonlyMap<NodeId, string[]>;
}

/**
 * Reduced labelling, the convention every FCA diagram uses.
 *
 * An attribute is written once, at the highest concept whose intent contains it
 * -- the one where no parent has it yet. An object is written once, at the
 * lowest concept whose extent still contains it. Reading upwards from an object
 * collects its attributes; reading down from an attribute collects its objects.
 * Without this, every node would repeat everything its neighbours already say.
 */
export function reducedLabels(
  state: GraphState,
  adjacency: Adjacency,
  meta: Pick<Meta, "objects" | "attributes">,
): ReducedLabels {
  const attributesAt = new Map<NodeId, string[]>();
  const objectsAt = new Map<NodeId, string[]>();

  for (const [id, node] of state.nodes) {
    const parentIntents = (adjacency.parents.get(id) ?? []).map(
      (parent) => new Set(state.nodes.get(parent)?.intent ?? []),
    );
    const own = node.intent.filter(
      (attribute) => !parentIntents.some((intent) => intent.has(attribute)),
    );
    if (own.length) {
      attributesAt.set(
        id,
        own.map((index) => meta.attributes[index] ?? String(index)),
      );
    }

    const childExtents = (adjacency.children.get(id) ?? []).map(
      (child) => new Set(state.nodes.get(child)?.extent ?? []),
    );
    const ownObjects = node.extent.filter(
      (object) => !childExtents.some((extent) => extent.has(object)),
    );
    if (ownObjects.length) {
      objectsAt.set(
        id,
        ownObjects.map((index) => meta.objects[index] ?? String(index)),
      );
    }
  }

  return { attributesAt, objectsAt };
}

/** Every node reachable downwards from `start`, inclusive. */
export function descendants(adjacency: Adjacency, start: NodeId): Set<NodeId> {
  return walk(adjacency.children, start);
}

/** Every node reachable upwards from `start`, inclusive. */
export function ancestors(adjacency: Adjacency, start: NodeId): Set<NodeId> {
  return walk(adjacency.parents, start);
}

function walk(edges: ReadonlyMap<NodeId, NodeId[]>, start: NodeId): Set<NodeId> {
  const seen = new Set<NodeId>([start]);
  const queue = [start];
  while (queue.length) {
    for (const next of edges.get(queue.pop()!) ?? []) {
      if (!seen.has(next)) {
        seen.add(next);
        queue.push(next);
      }
    }
  }
  return seen;
}
