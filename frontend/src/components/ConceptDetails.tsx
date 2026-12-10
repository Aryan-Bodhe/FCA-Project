/**
 * Everything about one concept, for the node that is pinned or hovered.
 *
 * Extent and intent are shown in full here (the tooltip abbreviates), because
 * this is where someone checks their reading of the diagram against the data.
 */
import type { NodeId, Trace } from "../api/types";
import type { Adjacency } from "../lattice/graph";
import type { GraphState } from "../stepping/stateAt";

interface Props {
  trace: Trace;
  state: GraphState;
  adjacency: Adjacency;
  node: NodeId | null;
  pinned: boolean;
}

export function ConceptDetails({ trace, state, adjacency, node, pinned }: Props) {
  const concept = node !== null ? state.nodes.get(node) : undefined;

  if (!concept || node === null) {
    return (
      <section className="panel">
        <div className="panel-title">
          <span>Concept</span>
        </div>
        {/* The space below stays empty until a node is picked, so say what
            will fill it rather than leaving a blank half-panel. */}
        <p className="placeholder">
          Hover a node to see its concept. Click one to keep it here and
          highlight everything above and below it.
        </p>
      </section>
    );
  }

  const parents = adjacency.parents.get(node) ?? [];
  const children = adjacency.children.get(node) ?? [];

  return (
    <section className="panel">
      <div className="panel-title">
        <span>
          Concept #{node} {pinned ? "(pinned)" : ""}
        </span>
        <span className="counter">step {concept.discoveredAt}</span>
      </div>

      <dl className="facts">
        <dt>Extent</dt>
        <dd>
          <div className="chips">
            {concept.extent.length === 0 && <em className="hint">no objects</em>}
            {concept.extent.map((index) => (
              <span className="chip object" key={index}>
                {trace.meta.objects[index]}
              </span>
            ))}
          </div>
        </dd>

        <dt>Intent</dt>
        <dd>
          <div className="chips">
            {concept.intent.length === 0 && <em className="hint">no attributes</em>}
            {concept.intent.map((index) => (
              <span className="chip attribute" key={index}>
                {trace.meta.attributes[index]}
              </span>
            ))}
          </div>
        </dd>

        <dt>Size</dt>
        <dd>
          {concept.extent.length} objects × {concept.intent.length} attributes
        </dd>

        <dt>Above</dt>
        <dd>{parents.length ? parents.map((id) => `#${id}`).join(", ") : "nothing (top)"}</dd>

        <dt>Below</dt>
        <dd>{children.length ? children.map((id) => `#${id}`).join(", ") : "nothing (bottom)"}</dd>
      </dl>
    </section>
  );
}
