/**
 * The cross-table the whole thing starts from.
 *
 * Shown next to the diagram and linked to it: hovering or pinning a concept
 * highlights its extent (rows) and its intent (columns), so the rectangle of
 * crosses that *is* the concept becomes visible in the data. That connection
 * between table and diagram is the thing most FCA explanations skip.
 */
import type { ContextDetail, NodeId, Trace } from "../api/types";
import type { GraphState } from "../stepping/stateAt";

interface Props {
  detail: ContextDetail;
  trace: Trace;
  state: GraphState;
  node: NodeId | null;
}

export function ContextTable({ detail, trace, state, node }: Props) {
  const concept = node !== null ? state.nodes.get(node) : undefined;

  // The trace may be built from a sub-context, so map its labels onto the
  // full table rather than assuming the indices line up.
  const extent = new Set((concept?.extent ?? []).map((i) => trace.meta.objects[i]));
  const intent = new Set((concept?.intent ?? []).map((i) => trace.meta.attributes[i]));

  return (
    <div className="cross-table-wrap">
      <table className="cross">
        <thead>
          <tr>
            <th scope="col">
              <span className="visually-hidden">Object</span>
            </th>
            {detail.attributes.map((attribute) => (
              <th
                key={attribute}
                scope="col"
                className={intent.has(attribute) ? "in-intent" : undefined}
              >
                {attribute}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {detail.objects.map((object, row) => {
            const inExtent = extent.has(object);
            return (
              <tr key={object}>
                <th scope="row" className={inExtent ? "in-extent" : undefined}>
                  {object}
                </th>
                {detail.attributes.map((attribute, column) => {
                  const on = detail.matrix[row]?.[column] === 1;
                  const inIntent = intent.has(attribute);
                  const classes = [on ? "on" : "off"];
                  if (inExtent && inIntent) classes.push("both");
                  else if (inExtent) classes.push("in-extent");
                  else if (inIntent) classes.push("in-intent");
                  return (
                    <td key={attribute} className={classes.join(" ")}>
                      {on ? "×" : "·"}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
