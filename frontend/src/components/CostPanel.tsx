/**
 * What each algorithm costs on the context currently selected.
 *
 * It is behind a button rather than loaded with everything else because it is
 * a benchmark: the server runs all four algorithms several times over to get a
 * time worth printing, which takes about a second. Nobody wants that on every
 * nudge of the minimum-support slider.
 *
 * The columns are chosen so that the row order is explainable. `work` is the
 * count of elementary operations and is exact -- it is the same number on any
 * machine, which is what makes it quotable in a report. Time is beside it as
 * the sanity check, not the evidence.
 */
import { useState } from "react";

import { api } from "../api/client";
import type { AlgorithmCost, AlgorithmId, MetricsResponse } from "../api/types";
import { useQuery } from "../api/useQuery";
import { useAppState, useDispatch } from "../state/store";
import { InfoNote } from "./InfoNote";

/** 1234567 -> "1.2M". Exact counts are in the expanded detail. */
function compact(value: number): string {
  if (value >= 1e6) return `${(value / 1e6).toFixed(1)}M`;
  if (value >= 1e4) return `${Math.round(value / 1e3)}k`;
  if (value >= 1e3) return `${(value / 1e3).toFixed(1)}k`;
  return String(value);
}

/** Peak allocation during the run. Always kB here: these contexts are small. */
function kilobytes(bytes: number): string {
  return `${(bytes / 1024).toFixed(1)}kB`;
}

function milliseconds(value: number): string {
  if (value >= 100) return `${Math.round(value)}ms`;
  if (value >= 10) return `${value.toFixed(1)}ms`;
  return `${value.toFixed(2)}ms`;
}

export function CostPanel({ drawn }: { drawn: number }) {
  const state = useAppState();
  const dispatch = useDispatch();
  const [open, setOpen] = useState(false);

  const selection = {
    context: state.context,
    objects: state.selectedObjects,
    attributes: state.selectedAttributes,
  };
  const key = open
    ? JSON.stringify([selection.context, selection.objects, selection.attributes])
    : null;
  const metrics = useQuery<MetricsResponse>(key, () => api.metrics(selection));

  return (
    <section className="panel">
      <div className="panel-title">
        <span className="label-row">
          Cost
          <InfoNote label="How this is counted">
            Every algorithm is run over the whole context, several times, and
            the fastest run is reported. <strong>Work</strong> counts elementary
            operations — reading one cell of the table, walking one element of a
            set — and is exact: it is the same number on any machine.
            <strong> Closures</strong> counts full closures of an attribute set.
            In-Close shows 1 because that is true: it closes once at the start and
            then only intersects extents, which is the whole idea of it.
          </InfoNote>
        </span>
        <button className="ghost" onClick={() => setOpen(!open)}>
          {open ? "hide" : "measure"}
        </button>
      </div>

      {!open && (
        <p className="hint">
          Run every algorithm on this context and compare what they cost.
        </p>
      )}

      {open && metrics.loading && <p className="hint">Benchmarking…</p>}

      {open && metrics.error && (
        <div className="notice error" role="alert">
          <strong>Could not measure</strong>
          {metrics.error.message}
        </div>
      )}

      {open && metrics.data?.tooLarge && (
        <div className="notice warn">
          <strong>Too big to benchmark</strong>
          {metrics.data.detail}
        </div>
      )}

      {open && metrics.data && metrics.data.rows.length > 0 && (
        <CostTable
          rows={metrics.data.rows}
          drawn={drawn}
          current={state.algorithm}
          onPick={(algorithm) => dispatch({ type: "setAlgorithm", algorithm })}
        />
      )}
    </section>
  );
}

function CostTable({
  rows,
  drawn,
  current,
  onPick,
}: {
  rows: AlgorithmCost[];
  /** How many concepts the diagram is actually showing. */
  drawn: number;
  current: AlgorithmId;
  onPick: (algorithm: AlgorithmId) => void;
}) {
  const [expanded, setExpanded] = useState<AlgorithmId | null>(null);
  // The caller only renders this with a non-empty, work-sorted list.
  const [cheapest] = rows;
  const dearest = rows[rows.length - 1];
  if (!cheapest || !dearest) return null;

  return (
    <>
      <table className="cost">
        <thead>
          <tr>
            <th scope="col">Algorithm</th>
            <th scope="col" className="number">
              Work
            </th>
            <th scope="col" className="number">
              Closures
            </th>
            <th scope="col" className="number">
              Time
            </th>
            <th scope="col" className="number">
              Peak
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.algorithm}
              className={row.algorithm === current ? "current" : undefined}
              onClick={() =>
                setExpanded(expanded === row.algorithm ? null : row.algorithm)
              }
            >
              <th scope="row">
                <button
                  className="link"
                  onClick={(event) => {
                    event.stopPropagation();
                    onPick(row.algorithm);
                  }}
                  title={`Switch to ${row.name}`}
                >
                  {row.name}
                </button>
              </th>
              <td className="number" title={`${row.work.toLocaleString()} operations`}>
                {compact(row.work)}
              </td>
              <td className="number">{compact(row.closures)}</td>
              <td className="number">{milliseconds(row.milliseconds)}</td>
              <td className="number" title={`${row.peakBytes.toLocaleString()} bytes`}>
                {kilobytes(row.peakBytes)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {expanded && <CostDetail row={rows.find((r) => r.algorithm === expanded)!} />}

      <p className="hint">
        All {rows.length} find the same {cheapest.concepts} concepts.{" "}
        {gap(dearest, cheapest)} Click a name to switch to it, a row to break it
        down.
      </p>

      {drawn < cheapest.concepts && (
        <p className="hint">
          The diagram is capped at {drawn}. These are measured over the whole
          enumeration, because stopping an algorithm part-way measures a
          different problem for each one — they reach the {drawn}th concept
          having searched different ground.
        </p>
      )}
    </>
  );
}

/** The spread between the two ends of the table, said the way round that reads. */
function gap(dearest: AlgorithmCost, cheapest: AlgorithmCost): string {
  const times = dearest.work / cheapest.work;
  if (times < 1.1) return `${dearest.name} does about the same work.`;
  const factor = times.toFixed(times < 10 ? 1 : 0);
  return `${dearest.name} does ${factor}\u00d7 the work of ${cheapest.name}.`;
}

function CostDetail({ row }: { row: AlgorithmCost }) {
  return (
    <dl className="facts cost-detail">
      <dt>Cells read</dt>
      <dd>{row.cells.toLocaleString()}</dd>
      <dt>Set operations</dt>
      <dd>{row.listOps.toLocaleString()}</dd>
      <dt>Candidates tested</dt>
      <dd>
        {row.candidates.toLocaleString()} ({row.rejected.toLocaleString()} rejected
        {row.absorbed > 0 && `, ${row.absorbed.toLocaleString()} absorbed`})
      </dd>
      <dt>Recursion depth</dt>
      <dd>{row.maxDepth === 0 ? "none — it iterates" : row.maxDepth}</dd>
      <dt>Timed over</dt>
      <dd>
        {row.runs} {row.runs === 1 ? "run" : "runs"}, fastest shown
      </dd>
    </dl>
  );
}
