/**
 * The lattice diagram.
 *
 * Positions come from the backend and are computed once on the *finished*
 * lattice, so a node never moves: stepping only reveals or hides it. That is
 * what makes the diagram feel like it is being built rather than redrawn.
 *
 * Plain SVG, because a graph library would bring its own layout and its own
 * opinions about interaction, and at these sizes a few hundred circles and
 * lines are nothing for the browser.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { NodeId, Trace } from "../api/types";
import { edgeKey, parseEdgeKey } from "../api/types";
import type { GraphState } from "../stepping/stateAt";
import type { NodeDisplay } from "../state/store";
import { exportJson, exportName, exportPng, exportSvg } from "./exportImage";
import { ancestors, buildAdjacency, descendants, reducedLabels } from "./graph";

/** Internal drawing space; the SVG scales it to whatever room it has. */
const WIDTH = 1000;
const HEIGHT = 680;
const PAD_X = 70;
const PAD_Y = 54;

const NODE_RADIUS = 7.5;
const MIN_ZOOM = 0.25;
const MAX_ZOOM = 8;

interface View {
  x: number;
  y: number;
  k: number;
}

const IDENTITY: View = { x: 0, y: 0, k: 1 };

export interface HoverInfo {
  node: NodeId;
  clientX: number;
  clientY: number;
}

interface Props {
  trace: Trace;
  state: GraphState;
  stepIndex: number;
  nodeDisplay: NodeDisplay;
  pinnedNode: NodeId | null;
  onPin: (node: NodeId | null) => void;
  onHover: (info: HoverInfo | null) => void;
  hoveredNode: NodeId | null;
}

export function LatticeCanvas({
  trace,
  state,
  stepIndex,
  nodeDisplay,
  pinnedNode,
  onPin,
  onHover,
  hoveredNode,
}: Props) {
  const [view, setView] = useState<View>(IDENTITY);
  const [panning, setPanning] = useState(false);
  const svgRef = useRef<SVGSVGElement>(null);
  const dragRef = useRef<{ x: number; y: number; view: View } | null>(null);

  // A different trace is a different diagram: start from a neutral view.
  const traceKey = `${trace.meta.dataset}/${trace.meta.algorithm}/${trace.meta.granularity}/${trace.meta.conceptCount}`;
  useEffect(() => setView(IDENTITY), [traceKey]);

  const positions = useMemo(() => {
    const layout = trace.layout ?? [];
    return layout.map(([x, y]) => ({
      x: PAD_X + (x ?? 0.5) * (WIDTH - 2 * PAD_X),
      y: PAD_Y + (y ?? 0.5) * (HEIGHT - 2 * PAD_Y),
    }));
  }, [trace.layout]);

  const adjacency = useMemo(() => buildAdjacency(state), [state]);

  const labels = useMemo(
    () =>
      nodeDisplay === "labels" ? reducedLabels(state, adjacency, trace.meta) : undefined,
    [nodeDisplay, state, adjacency, trace.meta],
  );

  const step = trace.steps[stepIndex];
  const focusNodes = useMemo(() => new Set(step?.focus?.nodes ?? []), [step]);
  const addedEdges = useMemo(
    () => new Set((step?.focus?.addedEdges ?? []).map(([p, c]) => edgeKey(p!, c!))),
    [step],
  );
  const ghostEdges = useMemo(
    () => (step?.focus?.removedEdges ?? []).map(([p, c]) => [p!, c!] as const),
    [step],
  );

  /*
   * Hovering or pinning a concept highlights everything above and below it:
   * those are exactly the concepts it is comparable with.
   *
   * The two halves are kept apart because reduced labelling reads in opposite
   * directions, and that is what decides which *labels* stay lit. An attribute
   * is written at the highest concept whose intent holds it, so it belongs to
   * the pinned concept's intent exactly when its label sits on that concept or
   * above it. An object is written at the lowest concept whose extent holds
   * it, so it belongs to the extent exactly when its label sits on it or
   * below. Lighting every label on the path would therefore promise more than
   * it means: an object labelled on an ancestor is not in the pinned extent.
   * Lit labels are exactly the Extent and Intent the side panel lists.
   */
  const highlight = pinnedNode ?? hoveredNode;
  const { related, above, below } = useMemo(() => {
    if (highlight === null || !state.nodes.has(highlight)) {
      return { related: null, above: null, below: null };
    }
    const up = ancestors(adjacency, highlight);
    const down = descendants(adjacency, highlight);
    return { related: new Set([...up, ...down]), above: up, below: down };
  }, [highlight, adjacency, state]);

  // ------------------------------------------------------------ pan & zoom

  const zoomBy = useCallback((factor: number, originX?: number, originY?: number) => {
    setView((current) => {
      const k = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, current.k * factor));
      const scale = k / current.k;
      const cx = originX ?? WIDTH / 2;
      const cy = originY ?? HEIGHT / 2;
      return {
        k,
        x: cx - (cx - current.x) * scale,
        y: cy - (cy - current.y) * scale,
      };
    });
  }, []);

  const toLocal = useCallback((clientX: number, clientY: number) => {
    const svg = svgRef.current;
    if (!svg) return { x: WIDTH / 2, y: HEIGHT / 2 };
    const rect = svg.getBoundingClientRect();
    // The viewBox is letterboxed by preserveAspectRatio; recover the scale.
    const scale = Math.min(rect.width / WIDTH, rect.height / HEIGHT);
    const offsetX = (rect.width - WIDTH * scale) / 2;
    const offsetY = (rect.height - HEIGHT * scale) / 2;
    return {
      x: (clientX - rect.left - offsetX) / scale,
      y: (clientY - rect.top - offsetY) / scale,
    };
  }, []);

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    // Registered manually so it can be non-passive and prevent page scroll.
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const { x, y } = toLocal(event.clientX, event.clientY);
      zoomBy(event.deltaY < 0 ? 1.12 : 1 / 1.12, x, y);
    };
    svg.addEventListener("wheel", onWheel, { passive: false });
    return () => svg.removeEventListener("wheel", onWheel);
  }, [toLocal, zoomBy]);

  const onPointerDown = (event: React.PointerEvent<SVGSVGElement>) => {
    if (event.button !== 0) return;
    dragRef.current = { x: event.clientX, y: event.clientY, view };
    setPanning(true);
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const onPointerMove = (event: React.PointerEvent<SVGSVGElement>) => {
    const drag = dragRef.current;
    if (!drag) return;
    const svg = svgRef.current;
    const rect = svg?.getBoundingClientRect();
    const scale = rect ? Math.min(rect.width / WIDTH, rect.height / HEIGHT) : 1;
    setView({
      ...drag.view,
      x: drag.view.x + (event.clientX - drag.x) / scale,
      y: drag.view.y + (event.clientY - drag.y) / scale,
    });
  };

  const endPan = (event: React.PointerEvent<SVGSVGElement>) => {
    if (dragRef.current) {
      const moved =
        Math.abs(event.clientX - dragRef.current.x) +
        Math.abs(event.clientY - dragRef.current.y);
      // A click that did not move is a click on the background: unpin.
      if (moved < 4 && event.target === svgRef.current) onPin(null);
    }
    dragRef.current = null;
    setPanning(false);
  };

  // ------------------------------------------------------------- rendering

  const visibleEdges = useMemo(() => [...state.edges].map(parseEdgeKey), [state.edges]);
  const visibleNodes = useMemo(
    () => [...state.nodes.keys()].sort((a, b) => a - b),
    [state.nodes],
  );

  if (visibleNodes.length === 0) {
    return (
      <svg ref={svgRef} className="lattice" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img">
        <title>The lattice is empty; press Next to find the first concept.</title>
      </svg>
    );
  }

  const dim = (id: NodeId) => related !== null && !related.has(id);

  /** `lit` is undefined when nothing is highlighted, and every label is full. */
  const labelClass = (kind: "attributes" | "objects", lit: boolean | undefined) =>
    lit === false ? `label ${kind} dimmed` : `label ${kind}`;
  const saveAs = exportName(trace.meta.dataset, trace.meta.algorithm, stepIndex);

  return (
    <>
      <svg
        ref={svgRef}
        className={panning ? "lattice panning" : "lattice"}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        preserveAspectRatio="xMidYMid meet"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={endPan}
        onPointerLeave={endPan}
        role="application"
        aria-label={`Concept lattice: ${visibleNodes.length} concepts, ${visibleEdges.length} edges`}
      >
        <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
          {visibleEdges.map(([parent, child]) => {
            const from = positions[parent];
            const to = positions[child];
            if (!from || !to) return null;
            const key = edgeKey(parent, child);
            const classes = ["edge"];
            if (addedEdges.has(key)) classes.push("added");
            else if (related?.has(parent) && related.has(child)) classes.push("related");
            else if (related !== null) classes.push("dimmed");
            return (
              <line
                key={key}
                className={classes.join(" ")}
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
              />
            );
          })}

          {/* An edge removed on this step: shown once, as a dashed ghost, so
              an insertion "between" two concepts is visible rather than silent. */}
          {ghostEdges.map(([parent, child]) => {
            const from = positions[parent];
            const to = positions[child];
            if (!from || !to) return null;
            return (
              <line
                key={`ghost-${parent}-${child}`}
                className="edge ghost"
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
              />
            );
          })}

          {visibleNodes.map((id) => {
            const position = positions[id];
            if (!position) return null;
            const node = state.nodes.get(id)!;
            const isNew = focusNodes.has(id);
            const classes = ["node"];
            if (isNew) classes.push(step?.kind === "concept_found" ? "new" : "flash");
            if (id === pinnedNode) classes.push("pinned");
            else if (related?.has(id)) classes.push("related");
            if (dim(id)) classes.push("dimmed");

            return (
              <g key={id}>
                <circle
                  className={classes.join(" ")}
                  cx={position.x}
                  cy={position.y}
                  r={isNew ? NODE_RADIUS + 2.5 : NODE_RADIUS}
                  tabIndex={0}
                  role="button"
                  aria-label={describe(trace, node.extent, node.intent, id)}
                  onPointerEnter={(event) =>
                    onHover({ node: id, clientX: event.clientX, clientY: event.clientY })
                  }
                  onPointerLeave={() => onHover(null)}
                  onFocus={(event) => {
                    const box = (event.target as SVGCircleElement).getBoundingClientRect();
                    onHover({ node: id, clientX: box.right, clientY: box.bottom });
                  }}
                  onBlur={() => onHover(null)}
                  onPointerDown={(event) => event.stopPropagation()}
                  onClick={(event) => {
                    event.stopPropagation();
                    onPin(pinnedNode === id ? null : id);
                  }}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onPin(pinnedNode === id ? null : id);
                    }
                  }}
                />
                {labels && (
                  <>
                    {labels.attributesAt.get(id) && (
                      <text
                        className={labelClass("attributes", above?.has(id))}
                        x={position.x}
                        y={position.y - NODE_RADIUS - 6}
                        textAnchor="middle"
                      >
                        {labels.attributesAt.get(id)!.join(", ")}
                      </text>
                    )}
                    {labels.objectsAt.get(id) && (
                      <text
                        className={labelClass("objects", below?.has(id))}
                        x={position.x}
                        y={position.y + NODE_RADIUS + 14}
                        textAnchor="middle"
                      >
                        {labels.objectsAt.get(id)!.join(", ")}
                      </text>
                    )}
                  </>
                )}
              </g>
            );
          })}
        </g>
      </svg>

      {/* Two jobs, so two groups: moving the view, and taking a copy of it. */}
      <div className="canvas-tools">
        <div className="group">
          <button className="icon" onClick={() => zoomBy(1.25)} aria-label="Zoom in" title="Zoom in">
            +
          </button>
          <button
            className="icon"
            onClick={() => zoomBy(1 / 1.25)}
            aria-label="Zoom out"
            title="Zoom out"
          >
            −
          </button>
          <button onClick={() => setView(IDENTITY)} title="Reset the view">
            Fit
          </button>
        </div>
        <div className="group">
          <button
            onClick={() => svgRef.current && exportSvg(svgRef.current, saveAs)}
            title="Save the diagram as it looks now, as SVG"
          >
            SVG
          </button>
          <button
            onClick={() => svgRef.current && void exportPng(svgRef.current, saveAs)}
            title="Save the diagram as it looks now, as PNG"
          >
            PNG
          </button>
          <button
            onClick={() => exportJson(trace, saveAs)}
            title="Save the whole trace, every step of it, as JSON"
          >
            Trace
          </button>
        </div>
      </div>
    </>
  );
}

function describe(trace: Trace, extent: number[], intent: number[], id: NodeId): string {
  const objects = extent.map((i) => trace.meta.objects[i]).join(", ") || "no objects";
  const attributes = intent.map((i) => trace.meta.attributes[i]).join(", ") || "no attributes";
  return `Concept ${id}. Extent: ${objects}. Intent: ${attributes}.`;
}
