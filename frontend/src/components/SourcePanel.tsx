/**
 * Choosing what to build a lattice from.
 *
 * This panel is where the size problem is handled. A concept lattice grows
 * exponentially -- the 100x50 benchmark here has 32,669 concepts -- so rather
 * than trying to draw everything, the user is given the two tools the FCA
 * literature uses to make a big context readable:
 *
 *   * a **sub-context**: untick attributes or objects you do not care about;
 *   * **minimum support**: keep only concepts whose extent has at least k
 *     objects, which is the iceberg lattice (the top slice of the real one).
 *
 * The concept count is estimated live from the backend, so the warning arrives
 * before a huge trace is generated rather than after.
 */
import { useId, useRef, useState } from "react";

import { api } from "../api/client";
import type { ContextDetail, DatasetSummary, Limits } from "../api/types";
import { useQuery } from "../api/useQuery";
import { useAppState, useDispatch } from "../state/store";
import { InfoNote } from "./InfoNote";

interface Props {
  datasets: DatasetSummary[];
  detail: ContextDetail | undefined;
  limits: Limits | undefined;
}

export function SourcePanel({ datasets, detail, limits }: Props) {
  const state = useAppState();
  const dispatch = useDispatch();
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const supportId = useId();

  const selection = {
    context: state.context,
    objects: state.selectedObjects,
    attributes: state.selectedAttributes,
    minSupport: state.minSupport,
  };

  const estimate = useQuery(
    detail ? `estimate:${JSON.stringify(selection)}` : null,
    () => api.estimate(selection),
  );

  const objectCount = state.selectedObjects?.length ?? detail?.objects.length ?? 0;
  const attributeCount = state.selectedAttributes?.length ?? detail?.attributes.length ?? 0;

  async function handleFile(file: File) {
    setUploadError(null);
    setUploading(true);
    try {
      const uploaded = await api.uploadCsv(await file.text(), file.name.replace(/\.csv$/i, ""));
      dispatch({ type: "setContext", context: { kind: "upload", id: uploaded.id } });
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : String(error));
    } finally {
      setUploading(false);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  return (
    <>
      <section className="panel">
        <div className="panel-title">
          <span>Context</span>
        </div>

        <div className="field">
          <label htmlFor="dataset">Dataset</label>
          <select
            id="dataset"
            value={state.context.kind === "dataset" ? state.context.id : ""}
            onChange={(event) =>
              dispatch({ type: "setContext", context: { kind: "dataset", id: event.target.value } })
            }
          >
            {state.context.kind === "upload" && (
              <option value="">{detail?.name ?? "Uploaded file"}</option>
            )}
            {datasets.map((dataset) => (
              <option key={dataset.id} value={dataset.id}>
                {dataset.name} ({dataset.objectCount}×{dataset.attributeCount})
              </option>
            ))}
          </select>
        </div>

        <div className="row" style={{ marginTop: 8 }}>
          <input
            ref={fileInput}
            id="upload"
            type="file"
            accept=".csv,text/csv"
            className="visually-hidden"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void handleFile(file);
            }}
          />
          <button onClick={() => fileInput.current?.click()} disabled={uploading}>
            {uploading ? "Checking…" : "Upload a CSV…"}
          </button>
          <InfoNote label="What the file should look like">
            First column: object names. Every other column: an attribute, with
            cells 0 or 1. Up to {limits?.maxObjects ?? 200} objects ×{" "}
            {limits?.maxAttributes ?? 50} attributes. Uploads stay in memory and
            are lost when the server restarts.
          </InfoNote>
        </div>

        {uploadError && (
          <div className="notice error" role="alert">
            <strong>That file could not be used</strong>
            {uploadError}
          </div>
        )}
      </section>

      <section className="panel">
        <div className="panel-title">
          <span>Size</span>
          <span className="counter">
            {objectCount}×{attributeCount}
          </span>
        </div>

        <Estimate
          loading={estimate.loading}
          error={estimate.error?.message}
          count={estimate.data?.conceptCount}
          hitCap={estimate.data?.hitCap}
          within={estimate.data?.withinDefaultLimit}
          cap={limits?.defaultMaxConcepts}
        />

        <div className="field" style={{ marginTop: 10 }}>
          <span className="label-row">
            <label htmlFor={supportId}>
              Minimum support: {state.minSupport === 0 ? "off" : `${state.minSupport} objects`}
            </label>
            <InfoNote label="What minimum support does">
              Keeps only concepts with at least this many objects — the iceberg
              lattice. Because extents only grow upwards, what is left is the top
              slice of the real lattice, not an arbitrary piece of it.
            </InfoNote>
          </span>
          <input
            id={supportId}
            type="range"
            min={0}
            max={Math.max(detail?.objects.length ?? 1, 1)}
            value={state.minSupport}
            onChange={(event) =>
              dispatch({ type: "setMinSupport", value: Number(event.target.value) })
            }
          />
        </div>
      </section>

      {detail && (
        <>
          <Checklist
            title="Attributes"
            all={detail.attributes}
            selected={state.selectedAttributes}
            onToggle={(label) =>
              dispatch({ type: "toggleAttribute", label, all: detail.attributes })
            }
            onAll={() => dispatch({ type: "setAttributes", labels: null })}
            onNone={() =>
              dispatch({ type: "setAttributes", labels: detail.attributes.slice(0, 1) })
            }
          />
          <Checklist
            title="Objects"
            all={detail.objects}
            selected={state.selectedObjects}
            onToggle={(label) => dispatch({ type: "toggleObject", label, all: detail.objects })}
            onAll={() => dispatch({ type: "setObjects", labels: null })}
            onNone={() => dispatch({ type: "setObjects", labels: detail.objects.slice(0, 1) })}
          />
        </>
      )}
    </>
  );
}

function Estimate({
  loading,
  error,
  count,
  hitCap,
  within,
  cap,
}: {
  loading: boolean;
  error: string | undefined;
  count: number | undefined;
  hitCap: boolean | undefined;
  within: boolean | undefined;
  cap: number | undefined;
}) {
  if (error) {
    return (
      <div className="notice error">
        <strong>Could not measure this context</strong>
        {error}
      </div>
    );
  }
  if (loading || count === undefined) {
    return <p className="hint">Counting concepts…</p>;
  }
  if (hitCap) {
    return (
      <div className="notice warn">
        <strong>More than {count} concepts</strong>
        Only the first {cap ?? 500} will be drawn. Untick some attributes or raise
        the minimum support to see a complete lattice.
      </div>
    );
  }
  if (!within) {
    return (
      <div className="notice warn">
        <strong>{count} concepts</strong>
        That is past the {cap ?? 500} drawn by default, so the diagram will be cut
        short.
      </div>
    );
  }
  return (
    <p className="hint">
      <strong>{count}</strong> concepts — the whole lattice will be drawn.
    </p>
  );
}

function Checklist({
  title,
  all,
  selected,
  onToggle,
  onAll,
  onNone,
}: {
  title: string;
  all: string[];
  selected: string[] | null;
  onToggle: (label: string) => void;
  onAll: () => void;
  onNone: () => void;
}) {
  const chosen = new Set(selected ?? all);

  // Collapsed by default: two full lists make the panel longer than the
  // window on any real context. The count in the summary says what is
  // selected without opening it.
  return (
    <details className="panel collapsible">
      <summary className="panel-title">
        <span>
          {title} ({chosen.size}/{all.length})
        </span>
      </summary>
      <div className="row list-actions">
        <button className="ghost" onClick={onAll} title={`Use every ${title.toLowerCase()}`}>
          all
        </button>
        <button className="ghost" onClick={onNone} title="Keep only the first">
          none
        </button>
      </div>
      <div className="checklist">
        {all.map((label) => (
          <label key={label} title={label}>
            <input type="checkbox" checked={chosen.has(label)} onChange={() => onToggle(label)} />
            {label}
          </label>
        ))}
      </div>
    </details>
  );
}
