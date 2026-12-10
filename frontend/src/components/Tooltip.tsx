/**
 * The hover card for a concept.
 *
 * Deliberately brief: full extent and intent live in the side panel. This is
 * for reading the diagram while moving over it, so it abbreviates long sets and
 * never steals the pointer.
 */
import type { NodeId, Trace } from "../api/types";
import type { Adjacency } from "../lattice/graph";
import type { GraphState } from "../stepping/stateAt";

const LIMIT = 6;

interface Props {
  trace: Trace;
  state: GraphState;
  adjacency: Adjacency;
  node: NodeId;
  x: number;
  y: number;
}

export function Tooltip({ trace, state, adjacency, node, x, y }: Props) {
  const concept = state.nodes.get(node);
  if (!concept) return null;

  const names = (indices: number[], source: string[]) => {
    const labels = indices.map((index) => source[index] ?? String(index));
    if (labels.length <= LIMIT) return labels.join(", ") || "∅";
    return `${labels.slice(0, LIMIT).join(", ")} … (+${labels.length - LIMIT})`;
  };

  // Keep the card inside the window.
  const left = Math.min(x + 14, window.innerWidth - 340);
  const top = Math.min(y + 14, window.innerHeight - 150);

  return (
    <div className="tooltip" style={{ left, top }} role="tooltip">
      <h4>Concept #{node}</h4>
      <dl className="facts">
        <dt>Extent</dt>
        <dd>{names(concept.extent, trace.meta.objects)}</dd>
        <dt>Intent</dt>
        <dd>{names(concept.intent, trace.meta.attributes)}</dd>
        <dt>Size</dt>
        <dd>
          {concept.extent.length} × {concept.intent.length}
        </dd>
        <dt>Neighbours</dt>
        <dd>
          {adjacency.parents.get(node)?.length ?? 0} above,{" "}
          {adjacency.children.get(node)?.length ?? 0} below
        </dd>
      </dl>
    </div>
  );
}
