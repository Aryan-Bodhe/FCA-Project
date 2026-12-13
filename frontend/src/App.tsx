/**
 * Wiring: fetch what is selected, replay it to the current step, draw it.
 *
 * The whole trace arrives in one response, so Back and Next are pure
 * client-side replay -- no request per click, and the same trace can be cached
 * and shared by URL.
 */
import { useCallback, useEffect, useMemo, useState } from "react";

import { api } from "./api/client";
import type { Trace } from "./api/types";
import { useQuery } from "./api/useQuery";
import { ConceptDetails } from "./components/ConceptDetails";
import { ContextTable } from "./components/ContextTable";
import { CostPanel } from "./components/CostPanel";
import { Controls } from "./components/Controls";
import { Explanation } from "./components/Explanation";
import { SourcePanel } from "./components/SourcePanel";
import { Tooltip } from "./components/Tooltip";
import { buildAdjacency } from "./lattice/graph";
import { LatticeCanvas, type HoverInfo } from "./lattice/LatticeCanvas";
import { useAppState, useDispatch, type NodeDisplay, resolveStep } from "./state/store";
import { createStepper } from "./stepping/stateAt";
import { toSearchParams } from "./urlState";

export default function App() {
  const state = useAppState();
  const dispatch = useDispatch();
  const [hover, setHover] = useState<HoverInfo | null>(null);

  const limits = useQuery("limits", () => api.limits());
  const datasets = useQuery("datasets", () => api.datasets());
  const algorithms = useQuery("algorithms", () => api.algorithms());

  const contextKey = `${state.context.kind}:${state.context.id}`;
  const detail = useQuery(contextKey, () => api.context(state.context));

  const traceParams = useMemo(
    () => ({
      context: state.context,
      objects: state.selectedObjects,
      attributes: state.selectedAttributes,
      minSupport: state.minSupport,
      algorithm: state.algorithm,
      granularity: state.granularity,
      layoutMode: state.layoutMode,
    }),
    [
      state.context,
      state.selectedObjects,
      state.selectedAttributes,
      state.minSupport,
      state.algorithm,
      state.granularity,
      state.layoutMode,
    ],
  );

  const trace = useQuery(`trace:${JSON.stringify(traceParams)}`, () => api.trace(traceParams));

  // How far navigation may go comes straight from the trace. It used to be
  // copied into the store, which gave two sources of truth: for a moment after
  // a trace arrived the copy was still 0, and in that window the whole
  // transport was disabled and Last silently did nothing. The actions that
  // move the step index now carry the bound instead.
  const stepCount = trace.data?.meta.stepCount ?? 0;
  // `null` means the end, so a freshly chosen lattice is on screen whole.
  const stepIndex = resolveStep(state.stepIndex, stepCount);

  const stepper = useMemo(
    () => (trace.data ? createStepper(trace.data) : undefined),
    [trace.data],
  );
  const graph = useMemo(
    () => stepper?.stateAt(stepIndex),
    [stepper, stepIndex],
  );
  const adjacency = useMemo(() => (graph ? buildAdjacency(graph) : undefined), [graph]);

  // ------------------------------------------------------------- playback

  useEffect(() => {
    if (!state.playing || !stepCount) return;
    if (stepIndex >= stepCount - 1) {
      dispatch({ type: "setPlaying", playing: false, stepCount });
      return;
    }
    const timer = setTimeout(
      () => dispatch({ type: "step", delta: 1, stepCount }),
      state.speedMs,
    );
    return () => clearTimeout(timer);
  }, [state.playing, stepIndex, state.speedMs, stepCount, dispatch]);

  // ------------------------------------------------------------- keyboard

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      // Never hijack typing or a focused form control.
      if (target && /^(INPUT|SELECT|TEXTAREA)$/.test(target.tagName)) return;
      if (event.metaKey || event.ctrlKey || event.altKey) return;

      switch (event.key) {
        case "ArrowRight":
          dispatch({ type: "step", delta: 1, stepCount });
          break;
        case "ArrowLeft":
          dispatch({ type: "step", delta: -1, stepCount });
          break;
        case "Home":
          dispatch({ type: "first" });
          break;
        case "End":
          dispatch({ type: "last", stepCount });
          break;
        case " ":
          dispatch({ type: "setPlaying", playing: !state.playing, stepCount });
          break;
        case "Escape":
          dispatch({ type: "pin", node: null });
          return;
        default:
          return;
      }
      event.preventDefault();
    };

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [dispatch, state.playing, stepCount]);

  // ------------------------------------------------------- shareable URL

  useEffect(() => {
    const search = toSearchParams(state);
    const url = `${window.location.pathname}?${search}`;
    window.history.replaceState(null, "", url);
  }, [state]);

  const onHover = useCallback(
    (info: HoverInfo | null) => {
      setHover(info);
      dispatch({ type: "hover", node: info?.node ?? null });
    },
    [dispatch],
  );

  const step = trace.data?.steps[stepIndex];
  const focusNode = state.pinnedNode ?? state.hoveredNode;

  return (
    <div className="app">
      <Header
        algorithms={algorithms.data ?? []}
        detailedSupported={
          algorithms.data?.find((a) => a.id === state.algorithm)?.supportsDetailed ?? true
        }
      />

      <aside className="left">
        <SourcePanel
          datasets={datasets.data ?? []}
          detail={detail.data}
          limits={limits.data}
        />
      </aside>

      <main className="canvas">
        {trace.error ? (
          <div className="empty">
            <div>
              <div className="notice error" style={{ textAlign: "left" }}>
                <strong>Could not build the lattice</strong>
                {trace.error.message}
              </div>
              <button onClick={trace.refetch}>Try again</button>
            </div>
          </div>
        ) : !trace.data || !graph || !stepper || !adjacency ? (
          <div className="empty">Building the trace…</div>
        ) : trace.data.meta.conceptCount === 0 ? (
          <EmptyLattice trace={trace.data} />
        ) : (
          <>
            <LatticeCanvas
              trace={trace.data}
              state={graph}
              stepIndex={stepIndex}
              nodeDisplay={state.nodeDisplay}
              pinnedNode={state.pinnedNode}
              hoveredNode={state.hoveredNode}
              onPin={(node) => dispatch({ type: "pin", node })}
              onHover={onHover}
            />
            <div className="canvas-overlay">
              {graph.nodes.size} concepts, {graph.edges.size} edges
              {trace.data.meta.truncated && " · partial"}
            </div>
            {state.nodeDisplay === "hover" && hover && (
              <Tooltip
                trace={trace.data}
                state={graph}
                adjacency={adjacency}
                node={hover.node}
                x={hover.clientX}
                y={hover.clientY}
              />
            )}
          </>
        )}
      </main>

      <div className="controls">
        {trace.data && stepper && (
          <Controls trace={trace.data} conceptStepIndices={stepper.conceptStepIndices()} />
        )}
      </div>

      <aside className="right">
        {trace.data?.meta.truncated && <TruncationNotice trace={trace.data} />}
        {trace.data && <Explanation trace={trace.data} step={step} />}
        {trace.data && graph && adjacency && (
          <ConceptDetails
            trace={trace.data}
            state={graph}
            adjacency={adjacency}
            node={focusNode}
            pinned={state.pinnedNode !== null}
          />
        )}
        {trace.data && <CostPanel drawn={trace.data.meta.conceptCount} />}
        {detail.data && trace.data && graph && (
          <section className="panel">
            <div className="panel-title">
              <span>Cross-table</span>
              <button className="ghost" onClick={() => dispatch({ type: "toggleContextTable" })}>
                {state.showContextTable ? "hide" : "show"}
              </button>
            </div>
            {state.showContextTable ? (
              <>
                <ContextTable
                  detail={detail.data}
                  trace={trace.data}
                  state={graph}
                  node={focusNode}
                />
                <p className="hint">
                  Hovering a concept shades its objects and its attributes. The
                  shaded block of crosses is the concept.
                </p>
              </>
            ) : (
              <p className="hint">The data the lattice was built from.</p>
            )}
          </section>
        )}
      </aside>
    </div>
  );
}

/**
 * A valid request can still describe a lattice with nothing in it: minimum
 * support above the number of objects selected rules out every concept,
 * including the top one. Saying "no concepts" is not enough -- say which
 * setting did it and which way to move it.
 */
function EmptyLattice({ trace }: { trace: Trace }) {
  const objects = trace.meta.objects.length;
  const support = trace.meta.minSupport ?? 0;
  const tooStrict = support > objects;

  return (
    <div className="empty">
      <div className="empty-card">
        <strong>No concepts to draw</strong>
        {tooStrict ? (
          <p>
            Minimum support is {support}, but only {objects}{" "}
            {objects === 1 ? "object is" : "objects are"} selected, so no concept
            can hold that many. Lower minimum support, or select more objects.
          </p>
        ) : (
          <p>
            Nothing in this context survives the current filters. Try lowering
            minimum support or selecting more attributes.
          </p>
        )}
      </div>
    </div>
  );
}

function TruncationNotice({ trace }: { trace: Trace }) {
  return (
    <div className="notice warn">
      <strong>Partial lattice</strong>
      Stopped after {trace.meta.conceptCount} concepts. Untick attributes or raise
      the minimum support in the panel on the left to see a complete diagram.
    </div>
  );
}

function Header({
  algorithms,
  detailedSupported,
}: {
  algorithms: { id: string; name: string; description: string }[];
  detailedSupported: boolean;
}) {
  const state = useAppState();
  const dispatch = useDispatch();
  const current = algorithms.find((a) => a.id === state.algorithm);

  return (
    <header className="bar">
      <div className="brand">
        <h1>Concept Lattice Visualiser</h1>
        <span>Formal Concept Analysis, one concept at a time</span>
      </div>

      <div className="field">
        <label htmlFor="algorithm">Algorithm</label>
        <select
          id="algorithm"
          value={state.algorithm}
          title={current?.description}
          onChange={(event) =>
            dispatch({
              type: "setAlgorithm",
              algorithm: event.target.value as typeof state.algorithm,
            })
          }
        >
          {algorithms.map((algorithm) => (
            <option key={algorithm.id} value={algorithm.id}>
              {algorithm.name}
            </option>
          ))}
        </select>
      </div>

      <div className="field">
        <label>Steps</label>
        <div className="segmented">
          <button
            aria-pressed={state.granularity === "concept"}
            onClick={() => dispatch({ type: "setGranularity", granularity: "concept" })}
            title="One step per concept discovered"
          >
            Concepts
          </button>
          <button
            aria-pressed={state.granularity === "detailed"}
            disabled={!detailedSupported}
            onClick={() => dispatch({ type: "setGranularity", granularity: "detailed" })}
            title="Also step through every candidate the algorithm tests"
          >
            Every decision
          </button>
        </div>
      </div>

      <div className="field">
        <label>Node labels</label>
        <div className="segmented">
          {(["hover", "labels", "off"] as NodeDisplay[]).map((mode) => (
            <button
              key={mode}
              aria-pressed={state.nodeDisplay === mode}
              onClick={() => dispatch({ type: "setNodeDisplay", display: mode })}
              title={
                mode === "hover"
                  ? "Show a concept when you point at it"
                  : mode === "labels"
                    ? "Reduced labelling: each object and attribute written once"
                    : "Plain nodes"
              }
            >
              {mode === "hover" ? "Hover" : mode === "labels" ? "Labels" : "Off"}
            </button>
          ))}
        </div>
      </div>

      <div className="field">
        <label htmlFor="layout">Layout</label>
        <select
          id="layout"
          value={state.layoutMode}
          onChange={(event) =>
            dispatch({
              type: "setLayoutMode",
              layoutMode: event.target.value as typeof state.layoutMode,
            })
          }
        >
          <option value="additive">Additive</option>
          <option value="layered">Layered</option>
        </select>
      </div>
    </header>
  );
}
