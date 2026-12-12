/**
 * Thin fetch wrapper around the backend.
 *
 * Every call goes to a relative `/api/...` URL: in development Vite proxies
 * that to the Python server, and in production FastAPI serves this app itself,
 * so there is one origin either way.
 */
import type {
  AlgorithmSummary,
  ContextDetail,
  ContextRef,
  DatasetSummary,
  EstimateResponse,
  MetricsResponse,
  Granularity,
  LayoutMode,
  Limits,
  Trace,
} from "./types";

/** An error the backend explained in its response body. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** 422 means the context itself is unusable, which the UI shows inline. */
  get isValidation(): boolean {
    return this.status === 422;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(
      "Could not reach the backend. Is it running on port 8000? " +
        "Start it with: uvicorn api.main:app --app-dir backend --port 8000",
      0,
    );
  }

  if (!response.ok) {
    throw new ApiError(await readErrorDetail(response), response.status);
  }
  return (await response.json()) as T;
}

async function readErrorDetail(response: Response): Promise<string> {
  try {
    const body = await response.json();
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      // FastAPI's own validation errors.
      return detail
        .map((item) => {
          const entry = item as { loc?: unknown[]; msg?: string };
          const where = entry.loc?.slice(1).join(".") ?? "";
          return where ? `${where}: ${entry.msg}` : (entry.msg ?? "invalid request");
        })
        .join("; ");
    }
  } catch {
    /* fall through to the generic message */
  }
  return `Request failed (${response.status} ${response.statusText}).`;
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

/** A sub-context selection: `null` means "keep everything". */
export interface Selection {
  context: ContextRef;
  objects?: string[] | null;
  attributes?: string[] | null;
  minSupport?: number;
}

export interface TraceParams extends Selection {
  algorithm: string;
  granularity: Granularity;
  layoutMode?: LayoutMode;
  maxConcepts?: number | null;
  maxSteps?: number | null;
}

export const api = {
  limits: () => request<Limits>("/api/limits"),
  datasets: () => request<DatasetSummary[]>("/api/datasets"),
  dataset: (id: string) => request<ContextDetail>(`/api/datasets/${encodeURIComponent(id)}`),
  upload: (id: string) => request<ContextDetail>(`/api/contexts/${encodeURIComponent(id)}`),
  algorithms: () => request<AlgorithmSummary[]>("/api/algorithms"),
  estimate: (selection: Selection) => postJson<EstimateResponse>("/api/estimate", selection),
  /** Benchmarks every algorithm. Slower than the rest by design. */
  metrics: (selection: Selection) => postJson<MetricsResponse>("/api/metrics", selection),
  trace: (params: TraceParams) => postJson<Trace>("/api/trace", params),

  /** Upload raw CSV text; the backend validates it and keeps it in memory. */
  uploadCsv: (csv: string, name?: string) =>
    request<ContextDetail>(
      `/api/contexts${name ? `?name=${encodeURIComponent(name)}` : ""}`,
      { method: "POST", headers: { "content-type": "text/plain" }, body: csv },
    ),

  /** Fetch a context whichever kind it is. */
  context: (ref: ContextRef) =>
    ref.kind === "upload" ? api.upload(ref.id) : api.dataset(ref.id),
};
