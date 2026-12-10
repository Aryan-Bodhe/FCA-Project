/**
 * All of the app's state, in one reducer.
 *
 * It is small enough that a store library would be more ceremony than help:
 * one context, one reducer, typed actions. The invariants that matter are kept
 * here rather than in components -- changing the context resets the selection,
 * the step index, and whatever was pinned, because none of those mean anything
 * against a different lattice.
 */
import {
  createContext,
  useContext,
  useMemo,
  useReducer,
  type Dispatch,
  type ReactNode,
} from "react";

import type { AlgorithmId, ContextRef, Granularity, LayoutMode, NodeId } from "../api/types";

export type NodeDisplay = "hover" | "labels" | "off";

export interface AppState {
  context: ContextRef;
  algorithm: AlgorithmId;
  granularity: Granularity;
  layoutMode: LayoutMode;

  /** `null` means "every object/attribute"; otherwise the chosen labels. */
  selectedObjects: string[] | null;
  selectedAttributes: string[] | null;
  minSupport: number;

  stepIndex: number;
  playing: boolean;
  speedMs: number;

  nodeDisplay: NodeDisplay;
  pinnedNode: NodeId | null;
  hoveredNode: NodeId | null;
  showContextTable: boolean;
}

export const initialState: AppState = {
  context: { kind: "dataset", id: "fca_airlines" },
  algorithm: "next_closure",
  granularity: "concept",
  layoutMode: "additive",
  selectedObjects: null,
  selectedAttributes: null,
  minSupport: 0,
  stepIndex: 0,
  playing: false,
  speedMs: 700,
  nodeDisplay: "hover",
  pinnedNode: null,
  hoveredNode: null,
  showContextTable: false,
};

export type Action =
  | { type: "setContext"; context: ContextRef }
  | { type: "setAlgorithm"; algorithm: AlgorithmId }
  | { type: "setGranularity"; granularity: Granularity }
  | { type: "setLayoutMode"; layoutMode: LayoutMode }
  | { type: "toggleAttribute"; label: string; all: string[] }
  | { type: "toggleObject"; label: string; all: string[] }
  | { type: "setAttributes"; labels: string[] | null }
  | { type: "setObjects"; labels: string[] | null }
  | { type: "setMinSupport"; value: number }
  // How far the step index may go is a property of the trace, not of this
  // store, so the actions that move it carry the bound with them. Keeping a
  // copy of stepCount in the store instead meant two sources of truth, and the
  // moment after a trace arrived -- when the copy was still 0 -- the transport
  // was dead: every button disabled, Last a no-op. See App.tsx.
  | { type: "goTo"; index: number; stepCount: number }
  | { type: "step"; delta: number; stepCount: number }
  | { type: "first" }
  | { type: "last"; stepCount: number }
  | { type: "nextConcept"; indices: number[]; stepCount: number }
  | { type: "previousConcept"; indices: number[] }
  | { type: "setPlaying"; playing: boolean; stepCount: number }
  | { type: "setSpeed"; speedMs: number }
  | { type: "setNodeDisplay"; display: NodeDisplay }
  | { type: "pin"; node: NodeId | null }
  | { type: "hover"; node: NodeId | null }
  | { type: "toggleContextTable" }
  | { type: "restore"; state: Partial<AppState> };

/** Changing what is being drawn invalidates where we are in the drawing. */
const resetView = {
  stepIndex: 0,
  playing: false,
  pinnedNode: null,
  hoveredNode: null,
} satisfies Partial<AppState>;

function toggle(current: string[] | null, label: string, all: string[]): string[] {
  const chosen = new Set(current ?? all);
  if (chosen.has(label)) chosen.delete(label);
  else chosen.add(label);
  // Keep the original order so the cross-table and the trace agree.
  return all.filter((item) => chosen.has(item));
}

const clamp = (value: number, max: number) => Math.min(Math.max(value, 0), Math.max(max, 0));

export function reducer(state: AppState, action: Action): AppState {
  switch (action.type) {
    case "setContext":
      return {
        ...state,
        ...resetView,
        context: action.context,
        selectedObjects: null,
        selectedAttributes: null,
        minSupport: 0,
      };

    case "setAlgorithm":
      return { ...state, ...resetView, algorithm: action.algorithm };

    case "setGranularity":
      return { ...state, ...resetView, granularity: action.granularity };

    case "setLayoutMode":
      return { ...state, layoutMode: action.layoutMode, playing: false };

    case "toggleAttribute": {
      const next = toggle(state.selectedAttributes, action.label, action.all);
      return {
        ...state,
        ...resetView,
        selectedAttributes: next.length === action.all.length ? null : next,
      };
    }

    case "toggleObject": {
      const next = toggle(state.selectedObjects, action.label, action.all);
      return {
        ...state,
        ...resetView,
        selectedObjects: next.length === action.all.length ? null : next,
      };
    }

    case "setAttributes":
      return { ...state, ...resetView, selectedAttributes: action.labels };

    case "setObjects":
      return { ...state, ...resetView, selectedObjects: action.labels };

    case "setMinSupport":
      return { ...state, ...resetView, minSupport: Math.max(0, action.value) };

    case "goTo":
      return { ...state, stepIndex: clamp(action.index, action.stepCount - 1) };

    case "step":
      return { ...state, stepIndex: clamp(state.stepIndex + action.delta, action.stepCount - 1) };

    case "first":
      return { ...state, stepIndex: 0, playing: false };

    case "last":
      return { ...state, stepIndex: Math.max(action.stepCount - 1, 0), playing: false };

    case "nextConcept": {
      const next = action.indices.find((index) => index > state.stepIndex);
      return { ...state, stepIndex: next ?? Math.max(action.stepCount - 1, 0) };
    }

    case "previousConcept": {
      const previous = [...action.indices].reverse().find((index) => index < state.stepIndex);
      return { ...state, stepIndex: previous ?? 0 };
    }

    case "setPlaying":
      // Starting play from the end would do nothing; rewind instead.
      return {
        ...state,
        playing: action.playing,
        stepIndex:
          action.playing && state.stepIndex >= action.stepCount - 1 ? 0 : state.stepIndex,
      };

    case "setSpeed":
      return { ...state, speedMs: action.speedMs };

    case "setNodeDisplay":
      return { ...state, nodeDisplay: action.display };

    case "pin":
      return { ...state, pinnedNode: action.node };

    case "hover":
      return { ...state, hoveredNode: action.node };

    case "toggleContextTable":
      return { ...state, showContextTable: !state.showContextTable };

    case "restore":
      return { ...state, ...action.state };
  }
}

const StateContext = createContext<AppState>(initialState);
const DispatchContext = createContext<Dispatch<Action>>(() => undefined);

export function AppProvider({
  children,
  initial,
}: {
  children: ReactNode;
  initial?: Partial<AppState>;
}) {
  const [state, dispatch] = useReducer(reducer, { ...initialState, ...initial });
  const value = useMemo(() => state, [state]);
  return (
    <StateContext.Provider value={value}>
      <DispatchContext.Provider value={dispatch}>{children}</DispatchContext.Provider>
    </StateContext.Provider>
  );
}

export const useAppState = (): AppState => useContext(StateContext);
export const useDispatch = (): Dispatch<Action> => useContext(DispatchContext);
