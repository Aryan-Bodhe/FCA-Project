/**
 * What the algorithm just did, in words.
 *
 * The sentence comes from the backend, written with the dataset's own labels,
 * so the explanation is identical to what the trace records -- the UI is not
 * paraphrasing the algorithm, it is quoting it.
 */
import type { AlgoInfo, Step, Trace } from "../api/types";

const KIND_LABEL: Record<Step["kind"], string> = {
  init: "Start",
  concept_found: "Concept found",
  candidate: "Candidate",
  reject: "Rejected",
  done: "Finished",
};

const OUTCOME_LABEL: Record<string, string> = {
  accepted: "Accepted",
  rejected: "Rejected",
  absorbed: "Absorbed into the closure",
};

export function Explanation({ trace, step }: { trace: Trace; step: Step | undefined }) {
  if (!step) return null;

  const outcome = step.algo?.outcome;
  const tagClass = outcome === "absorbed" ? "absorbed" : step.kind;
  const tagText = outcome ? (OUTCOME_LABEL[outcome] ?? KIND_LABEL[step.kind]) : KIND_LABEL[step.kind];

  return (
    <section className="panel">
      <div className="panel-title">
        <span>This step</span>
      </div>
      {/* Outcome, sentence and supporting facts are one card: the card's left
          edge carries the outcome colour, so it changes as you step. */}
      <div className={`explanation ${tagClass}`}>
        <span className={`kind-tag ${tagClass}`}>{tagText}</span>
        <p aria-live="polite">{step.message}</p>
        {step.algo && <AlgoFacts algo={step.algo} trace={trace} />}
      </div>
    </section>
  );
}

function AlgoFacts({ algo, trace }: { algo: AlgoInfo; trace: Trace }) {
  const attributes = (indices: number[] | null | undefined) =>
    indices && indices.length
      ? indices.map((i) => trace.meta.attributes[i]).join(", ")
      : "∅";
  const objects = (indices: number[] | null | undefined) =>
    indices && indices.length ? indices.map((i) => trace.meta.objects[i]).join(", ") : "∅";

  return (
    <dl className="facts">
      <dt>Depth</dt>
      <dd>{algo.depth ?? 0}</dd>

      {algo.attribute !== null && algo.attribute !== undefined && (
        <>
          <dt>Attribute</dt>
          <dd>
            <span className="chip attribute">{trace.meta.attributes[algo.attribute]}</span>
          </dd>
        </>
      )}

      <dt>Candidate intent</dt>
      <dd>{attributes(algo.candidateIntent)}</dd>

      {algo.candidateExtent && (
        <>
          <dt>Its extent</dt>
          <dd>{objects(algo.candidateExtent)}</dd>
        </>
      )}

      {algo.closure && (
        <>
          <dt>Closure</dt>
          <dd>{attributes(algo.closure)}</dd>
        </>
      )}
    </dl>
  );
}
