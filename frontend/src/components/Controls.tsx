/**
 * The transport bar: where in the construction we are, and how to move.
 *
 * In `detailed` mode most steps are candidate tests rather than discoveries, so
 * the slider is marked with a tick at each concept and there are buttons that
 * jump between them -- otherwise finding the next actual concept means clicking
 * Next a dozen times.
 */
import type { Trace } from "../api/types";
import { resolveStep, useAppState, useDispatch } from "../state/store";

interface Props {
  trace: Trace;
  conceptStepIndices: number[];
}

export function Controls({ trace, conceptStepIndices }: Props) {
  const { stepIndex: rawStep, playing, speedMs } = useAppState();
  const stepCount = trace.meta.stepCount;
  const dispatch = useDispatch();
  // `null` means the end; resolve it against the trace we are rendering.
  const stepIndex = resolveStep(rawStep, stepCount);

  const last = Math.max(stepCount - 1, 0);
  const atStart = stepIndex <= 0;
  const atEnd = stepIndex >= last;
  const detailed = trace.meta.granularity === "detailed";

  const concepts = trace.steps
    .slice(0, stepIndex + 1)
    .filter((step) => step.kind === "concept_found").length;

  return (
    <div className="controls" role="group" aria-label="Playback controls">
      {/* Row one: the scrub bar, full width, so 381 detailed steps are
          actually reachable. Row two is three columns with the transport in
          the middle, which puts play in the centre of the window whatever
          sits either side of it. */}
      <div className="scrub">
        <input
          type="range"
          min={0}
          max={last}
          value={stepIndex}
          onChange={(event) =>
            dispatch({ type: "goTo", index: Number(event.target.value), stepCount })
          }
          aria-label={`Step ${stepIndex} of ${last}`}
          aria-valuetext={trace.steps[stepIndex]?.message}
        />
        {detailed && last > 0 && (
          <div className="ticks" aria-hidden="true">
            {conceptStepIndices.map((index) => (
              <i key={index} style={{ left: `${(index / last) * 100}%` }} />
            ))}
          </div>
        )}
      </div>

      <div className="bar">
      <label className="speed" title="Delay between steps while playing">
        <span className="visually-hidden">Playback speed</span>
        <input
          type="range"
          min={100}
          max={2000}
          step={100}
          value={2100 - speedMs}
          onChange={(event) =>
            dispatch({ type: "setSpeed", speedMs: 2100 - Number(event.target.value) })
          }
        />
        <span className="counter">{(speedMs / 1000).toFixed(1)}s</span>
      </label>

      <div className="transport">
        <button
          className="icon"
          onClick={() => dispatch({ type: "first" })}
          disabled={atStart}
          title="First step (Home)"
          aria-label="First step"
        >
          ⏮
        </button>
        <button
          className="icon"
          onClick={() => dispatch({ type: "step", delta: -1, stepCount })}
          disabled={atStart}
          title="Previous step (Left arrow)"
          aria-label="Previous step"
        >
          ◀
        </button>
        <button
          className="primary icon play"
          onClick={() => dispatch({ type: "setPlaying", playing: !playing, stepCount })}
          title={playing ? "Pause (Space)" : "Play from the start (Space)"}
          aria-label={playing ? "Pause" : "Play"}
        >
          {playing ? "❚❚" : "▶"}
        </button>
        <button
          className="icon"
          onClick={() => dispatch({ type: "step", delta: 1, stepCount })}
          disabled={atEnd}
          title="Next step (Right arrow)"
          aria-label="Next step"
        >
          ▶
        </button>
        <button
          className="icon"
          onClick={() => dispatch({ type: "last", stepCount })}
          disabled={atEnd}
          title="Last step (End)"
          aria-label="Last step"
        >
          ⏭
        </button>
      </div>

      <div className="readout">
        {detailed && (
          <div className="row">
            <button
              onClick={() =>
                dispatch({ type: "previousConcept", indices: conceptStepIndices, stepCount })
              }
              disabled={atStart}
              title="Jump back to the previous concept"
            >
              ◀ Concept
            </button>
            <button
              onClick={() =>
                dispatch({ type: "nextConcept", indices: conceptStepIndices, stepCount })
              }
              disabled={atEnd}
              title="Skip the candidate tests and jump to the next concept"
            >
              Concept ▶
            </button>
          </div>
        )}
        <span className="counter">
          <span>
            Step {stepIndex}/{last}
          </span>
          <span className="counter-concepts">
            {concepts}/{trace.meta.conceptCount} concepts
          </span>
        </span>
      </div>
      </div>
    </div>
  );
}
