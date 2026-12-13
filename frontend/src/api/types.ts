/**
 * Convenient aliases over the generated OpenAPI types.
 *
 * `schema.d.ts` is produced by `npm run gen:types` from `docs/openapi.json`,
 * which the backend exports and a pytest check keeps current. Nothing here is
 * hand-written, so the frontend cannot drift from the API.
 */
import type { components } from "./schema";

type S = components["schemas"];

export type Trace = S["Trace"];
export type Meta = S["Meta"];
export type Step = S["Step"];
export type Focus = S["Focus"];
export type AlgoInfo = S["AlgoInfo"];

export type AddNode = S["AddNode"];
export type AddEdge = S["AddEdge"];
export type RemoveEdge = S["RemoveEdge"];
export type GraphOp = AddNode | AddEdge | RemoveEdge;

export type DatasetSummary = S["DatasetSummary"];
export type ContextDetail = S["ContextDetail"];
export type AlgorithmSummary = S["AlgorithmSummary"];
export type EstimateResponse = S["EstimateResponse"];
export type MetricsResponse = S["MetricsResponse"];
export type AlgorithmCost = S["AlgorithmCost"];
export type Limits = S["Limits"];
export type ContextRef = S["ContextRef"];

export type AlgorithmId = AlgorithmSummary["id"];
export type Granularity = Meta["granularity"];
export type LayoutMode = NonNullable<Meta["layoutMode"]>;
export type StepKind = Step["kind"];
export type Outcome = NonNullable<AlgoInfo["outcome"]>;

/** A node id is its discovery order within one trace. */
export type NodeId = number;
/** `[parent, child]`; the parent is the superconcept, with the larger extent. */
export type Edge = readonly [NodeId, NodeId];

export const isAddNode = (op: GraphOp): op is AddNode => op.op === "add_node";
export const isAddEdge = (op: GraphOp): op is AddEdge => op.op === "add_edge";
export const isRemoveEdge = (op: GraphOp): op is RemoveEdge => op.op === "remove_edge";

/** Stable key for an edge, so edges can live in a Set or a Map. */
export const edgeKey = (parent: NodeId, child: NodeId): string => `${parent}->${child}`;

export const parseEdgeKey = (key: string): Edge => {
  const [parent, child] = key.split("->");
  return [Number(parent), Number(child)] as const;
};
