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
import { Controls } from "./components/Controls";
import { Explanation } from "./components/Explanation";
import { SourcePanel } from "./components/SourcePanel";
import { Tooltip } from "./components/Tooltip";
import { buildAdjacency } from "./lattice/graph";
import { LatticeCanvas, type HoverInfo } from "./lattice/LatticeCanvas";
import { useAppState, useDispatch, type NodeDisplay } from "./state/store";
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

  // Tell the store how long the trace is, so navigation can clamp.
  //
  // This is dispatched during render, not from an effect, on purpose. An effect
  // runs after the browser has already painted, which left one frame where the
  // trace was on screen but the store still said stepCount === 0 -- so every
  // transport button was disabled and Last did nothing. React re-runs the
  // render immediately with the new state, before paint, so the window is gone.
  const stepCount = trace.data?.meta.stepCount ?? 0;
  if (stepCount && stepCount !== state.stepCount) {
    dispatch({ type: "traceLoaded", stepCount });
  }

  const stepper = useMemo(
    () => (trace.data ? createStepper(trace.data) : undefined),
    [trace.data],
  );
  const graph = useMemo(
    () => stepper?.stateAt(state.stepIndex),
    [stepper, state.stepIndex],
  );
  const adjacency = useMemo(() => (graph ? buildAdjacency(graph) : undefined), [graph]);

  // ------------------------------------------------------------- playback

  useEffect(() => {
    if (!state.playing || !stepCount) return;
    if (state.stepIndex >= stepCount - 1) {
      dispatch({ type: "setPlaying", playing: false });
      return;
    }
    const timer = setTimeout(
      () => dispatch({ type: "step", delta: 1 }),
      state.speedMs,
    );
    return () => clearTimeout(timer);
  }, [state.playing, state.stepIndex, state.speedMs, stepCount, dispatch]);

  // ------------------------------------------------------------- keyboard

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      // Never hijack typing or a focused form control.
      if (target && /^(INPUT|SELECT|TEXTAREA)$/.test(target.tagName)) return;
      if (event.metaKey || event.ctrlKey || event.altKey) return;

      switch (event.key) {
        case "ArrowRight":
          dispatch({ type: "step", delta: 1 });
          break;
        case "ArrowLeft":
          dispatch({ type: "step", delta: -1 });
          break;
        case "Home":
          dispatch({ type: "first" });
          break;
        case "End":
          dispatch({ type: "last" });
          break;
        case " ":
          dispatch({ type: "setPlaying", playing: !state.playing });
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
  }, [dispatch, state.playing]);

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

  const step = trace.data?.steps[state.stepIndex];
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
        ) : (
          <>
            <LatticeCanvas
              trace={trace.data}
              state={graph}
              stepIndex={state.stepIndex}
              nodeDisplay={state.nodeDisplay}
              pinnedNode={state.pinnedNode}
              hoveredNode={state.hoveredNode}
              onPin={(node) => dispatch({ type: "pin", node })}
              onHover={onHover}
            />
            <div className="canvas-overlay">
              {graph.nodes.size} concepts · {graph.edges.size} edges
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
