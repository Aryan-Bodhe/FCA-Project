/**
 * Replaying a trace up to a given step.
 *
 * This is the TypeScript mirror of `backend/tracing/replay.py`: apply the ops
 * of steps `0..k` and you get exactly the diagram as it looked at step `k`.
 * Keeping the two in step is what lets the backend's tests guarantee what the
 * UI will draw.
 *
 * Stepping backwards is the same forward replay from a checkpoint rather than
 * an inverse operation, so Back can never drift away from Next.
 */
import type { NodeId, Step, Trace } from "../api/types";
import { edgeKey, isAddEdge, isAddNode, isRemoveEdge } from "../api/types";

export interface ConceptNode {
  readonly id: NodeId;
  /** Object indices into `trace.meta.objects`, ascending. */
  readonly extent: number[];
  /** Attribute indices into `trace.meta.attributes`, ascending. */
  readonly intent: number[];
  /** Index of the step that introduced this concept. */
  readonly discoveredAt: number;
}

export interface GraphState {
  readonly nodes: Map<NodeId, ConceptNode>;
  /** Edge keys, `"parent->child"`. */
  readonly edges: Set<string>;
}

/** How often to snapshot, so a slider jump never replays more than this many steps. */
export const CHECKPOINT_INTERVAL = 25;

export class ReplayError extends Error {}

const emptyState = (): GraphState => ({ nodes: new Map(), edges: new Set() });

const cloneState = (state: GraphState): GraphState => ({
  nodes: new Map(state.nodes),
  edges: new Set(state.edges),
});

function applyStep(state: GraphState, step: Step): void {
  for (const op of step.ops ?? []) {
    if (isAddNode(op)) {
      if (state.nodes.has(op.id)) {
        throw new ReplayError(`add_node: ${op.id} already exists (step ${step.index})`);
      }
      state.nodes.set(op.id, {
        id: op.id,
        extent: op.extent,
        intent: op.intent,
        discoveredAt: step.index,
      });
    } else if (isAddEdge(op)) {
      if (!state.nodes.has(op.source) || !state.nodes.has(op.target)) {
        throw new ReplayError(`add_edge: unknown endpoint (step ${step.index})`);
      }
      state.edges.add(edgeKey(op.source, op.target));
    } else if (isRemoveEdge(op)) {
      const key = edgeKey(op.source, op.target);
      if (!state.edges.has(key)) {
        throw new ReplayError(`remove_edge: ${key} is not present (step ${step.index})`);
      }
      state.edges.delete(key);
    }
  }
}

export interface Stepper {
  readonly trace: Trace;
  readonly lastIndex: number;
  /** The graph after steps `0..index` (clamped into range). */
  stateAt(index: number): GraphState;
  /** The finished lattice. */
  finalState(): GraphState;
  /** Indices of the steps where a concept appeared, ascending. */
  conceptStepIndices(): number[];
}

/**
 * Build a stepper for one trace. Checkpoints are filled in as they are passed,
 * so jumping around with the slider stays cheap on long traces.
 */
export function createStepper(trace: Trace): Stepper {
  const steps = trace.steps;
  const lastIndex = Math.max(steps.length - 1, 0);
  const checkpoints = new Map<number, GraphState>([[-1, emptyState()]]);

  let conceptIndices: number[] | undefined;

  function stateAt(index: number): GraphState {
    const target = Math.min(Math.max(index, -1), lastIndex);

    let from = Math.floor((target + 1) / CHECKPOINT_INTERVAL) * CHECKPOINT_INTERVAL - 1;
    while (from >= -1 && !checkpoints.has(from)) from -= CHECKPOINT_INTERVAL;
    if (from < -1) from = -1;

    const state = cloneState(checkpoints.get(from)!);
    for (let i = from + 1; i <= target; i++) {
      const step = steps[i];
      if (step) applyStep(state, step);
      if ((i + 1) % CHECKPOINT_INTERVAL === 0) checkpoints.set(i, cloneState(state));
    }
    return state;
  }

  return {
    trace,
    lastIndex,
    stateAt,
    finalState: () => stateAt(lastIndex),
    conceptStepIndices: () => {
      conceptIndices ??= steps
        .filter((step) => step.kind === "concept_found")
        .map((step) => step.index);
      return conceptIndices;
    },
  };
}

/** The step a given index refers to, if any. */
export const stepAt = (trace: Trace, index: number): Step | undefined => trace.steps[index];
