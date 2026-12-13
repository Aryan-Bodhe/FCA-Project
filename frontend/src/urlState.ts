/**
 * The view state that belongs in the address bar.
 *
 * A link should reopen the same lattice at the same step: that is how someone
 * puts a particular moment of an algorithm into a report or a slide. Only
 * what identifies the view is stored; transient things (hover, pin, playing)
 * are not.
 */
import type { AlgorithmId } from "./api/types";
import type { AppState } from "./state/store";

type Shared = Pick<
  AppState,
  | "context"
  | "algorithm"
  | "granularity"
  | "layoutMode"
  | "minSupport"
  | "stepIndex"
  | "nodeDisplay"
  | "selectedAttributes"
  | "selectedObjects"
>;

/*
 * The ids a link may carry. A hardcoded list here once fell behind the API and
 * silently dropped `lcm` from shared links -- the page opened on the wrong
 * algorithm with no error anywhere. `Covers` makes that a compile error
 * instead: add an algorithm to the backend, regenerate the types, and this
 * file stops building until the id is added here.
 */
const ALGORITHM_IDS = ["next_closure", "close_by_one", "in_close", "lcm"] as const;

type Covers = Exclude<AlgorithmId, (typeof ALGORITHM_IDS)[number]> extends never
  ? typeof ALGORITHM_IDS
  : ["urlState.ts is missing an algorithm id that the API now serves"];

const KNOWN_ALGORITHMS: Covers = ALGORITHM_IDS;

const isAlgorithm = (value: string | null): value is AlgorithmId =>
  (KNOWN_ALGORITHMS as readonly string[]).includes(value ?? "");

const LIST_SEPARATOR = "\u001f"; // a separator no label will contain

const encodeList = (labels: string[] | null): string | null =>
  labels === null ? null : labels.join(LIST_SEPARATOR);

const decodeList = (value: string | null): string[] | null =>
  value === null ? null : value.split(LIST_SEPARATOR).filter(Boolean);

/** A finite number from the query, or `undefined` if absent or rubbish. */
function readNumber(params: URLSearchParams, key: string): number | undefined {
  const raw = params.get(key);
  if (raw === null || raw.trim() === "") return undefined;
  const value = Number(raw);
  return Number.isFinite(value) ? value : undefined;
}

export function readUrlState(search: string = window.location.search): Partial<AppState> {
  const params = new URLSearchParams(search);
  const state: Partial<AppState> = {};

  const dataset = params.get("dataset");
  const upload = params.get("upload");
  if (upload) state.context = { kind: "upload", id: upload };
  else if (dataset) state.context = { kind: "dataset", id: dataset };

  const algorithm = params.get("algorithm");
  if (isAlgorithm(algorithm)) state.algorithm = algorithm;

  const granularity = params.get("granularity");
  if (granularity === "concept" || granularity === "detailed") state.granularity = granularity;

  const layout = params.get("layout");
  if (layout === "additive" || layout === "layered") state.layoutMode = layout;

  const display = params.get("labels");
  if (display === "hover" || display === "labels" || display === "off") {
    state.nodeDisplay = display;
  }

  const step = readNumber(params, "step");
  if (step !== undefined && step >= 0) state.stepIndex = step;

  const support = readNumber(params, "minSupport");
  if (support !== undefined && support > 0) state.minSupport = support;

  const attributes = decodeList(params.get("attributes"));
  if (attributes?.length) state.selectedAttributes = attributes;

  const objects = decodeList(params.get("objects"));
  if (objects?.length) state.selectedObjects = objects;

  return state;
}

export function toSearchParams(state: Shared): string {
  const params = new URLSearchParams();

  if (state.context.kind === "upload") params.set("upload", state.context.id);
  else params.set("dataset", state.context.id);

  params.set("algorithm", state.algorithm);
  if (state.granularity !== "concept") params.set("granularity", state.granularity);
  if (state.layoutMode !== "additive") params.set("layout", state.layoutMode);
  if (state.nodeDisplay !== "labels") params.set("labels", state.nodeDisplay);
  if (state.minSupport > 0) params.set("minSupport", String(state.minSupport));
  // No `step` means "the end", which is also what a bare link should open.
  if (state.stepIndex !== null && state.stepIndex > 0) {
    params.set("step", String(state.stepIndex));
  }

  const attributes = encodeList(state.selectedAttributes);
  if (attributes) params.set("attributes", attributes);
  const objects = encodeList(state.selectedObjects);
  if (objects) params.set("objects", objects);

  return params.toString();
}
