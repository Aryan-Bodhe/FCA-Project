# Frontend — step-by-step concept lattice visualiser

A small React + TypeScript app that plays a `Trace` from the backend: you pick a
context and an algorithm, and watch the concept lattice get built one concept at
a time.

## Running

The backend serves this app once it is built, so for a normal run you only need
one process:

```bash
npm install
npm run build                       # writes dist/
cd .. && uvicorn api.main:app --app-dir backend --port 8000
# open http://localhost:8000
```

For frontend work, run Vite's dev server alongside the backend. It proxies
`/api` to `http://127.0.0.1:8000` (override with `FCA_API_URL`):

```bash
npm run dev                         # http://localhost:5173
```

## Scripts

| command | what it does |
|---|---|
| `npm run dev` | Vite dev server with hot reload |
| `npm run build` | type-check, then build to `dist/` |
| `npm run preview` | serve the built `dist/` |
| `npm test` | Vitest, once |
| `npm run test:watch` | Vitest in watch mode |
| `npm run typecheck` | `tsc --noEmit` |
| `npm run gen:types` | regenerate `src/api/schema.d.ts` from `../docs/openapi.json` |

`src/api/schema.d.ts` is generated, not hand-written. After changing a backend
schema, regenerate `docs/openapi.json` (`python3 backend/scripts/export_openapi.py`)
and then run `npm run gen:types`.

## How it is put together

```text
api/          typed client over docs/openapi.json, plus a ~50-line query cache
state/        one useReducer store: selection, step index, playback, pinning
stepping/     stateAt(trace, k) -- replays the trace's ops up to step k
lattice/      the SVG canvas, reduced labelling, graph helpers
components/   source panel, controls, explanation, concept details, cross-table
```

Two things are worth knowing before changing any of it:

**Positions come from the backend.** `trace.layout` holds one position per
concept, computed once on the *finished* lattice. Stepping only reveals nodes;
it never moves them. That is the whole reason the diagram is readable while it
builds — if layout were recomputed per step, every node would jump on every
click.

**`stepping/stateAt.ts` mirrors `backend/tracing/replay.py`.** They apply the
same ops with the same validation, and `src/stepping/stateAt.test.ts` checks the
result against the golden traces in `docs/examples/`. If you change one, change
the other.

## Dependencies

React and React DOM, and nothing else at runtime — no graph library, no state
library, no CSS framework. The SVG canvas, the pan/zoom, the store and the query
cache are each small enough to read in one sitting, which is the point: this is
a teaching tool, and its own source should be legible too.
