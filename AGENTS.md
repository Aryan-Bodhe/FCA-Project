# FCA-Project Agent Guide

This file is the repository's operational map for future coding agents. Read it
before changing code. The project is a small, research-oriented Python
implementation of Formal Concept Analysis (FCA): it reads a binary formal
context, enumerates formal concepts with several algorithms, and builds/draws a
concept lattice. There is no production web application in the current
checkout, despite the README diagrams referring to a future FastAPI/React
visualisation.

## Repository status and scope

- The repository is `Aryan-Bodhe/FCA-Project`.
- A root `pyproject.toml` exists, but it only declares dependencies and
  tool config (pytest `testpaths`/`pythonpath`, ruff); it is **not** a package
  definition. There is no `setup.py`, `requirements.txt` or CI configuration.
  There **is** a root `Makefile` (see below) and `frontend/package-lock.json`.
- The code is not installed as a package. Imports assume `backend` is on
  `sys.path` (normally by running from `backend/` or setting
  `PYTHONPATH=backend`).
- The current worktree may contain local changes in `backend/main.py` (the
  research demo, which the owner edits to switch datasets) and generated
  `__pycache__` directories. Do not discard those changes while working, and
  stage explicit paths rather than `git add -A`.
- `backend/temp/` and `backend/testing/` are ignored by `.gitignore`, but
  files currently exist there and are part of the local research workspace.
  `resch.ipynb`, `hasse_diagram.png` and `gviz.py` live under `backend/temp/`.
- The root `app.py` is the deployment entrypoint (it was an empty
  placeholder until Vercel needed one). `frontend/main.py` no longer
  exists: `frontend/` is now a Vite + React + TypeScript app.

## Architecture

The active implementation has three layers:

1. **Context/model layer** (`backend/models/`): converts a pandas DataFrame or
   CSV into a normalized integer-indexed formal context and represents a
   formal concept.
2. **Algorithm layer** (`backend/algorithms/`): enumerates closed attribute
   sets using NextClosure, Close-by-One, or In-Close. All active algorithms
   yield `FormalConcept` instances lazily.
3. **Graphing layer** (`backend/graphing/`): consumes the yielded concepts and
   incrementally constructs a NetworkX directed acyclic graph representing
   the concept order. `ConceptLattice.draw()` renders it with matplotlib.

The intended pipeline is:

```text
CSV/DataFrame
  -> FormalContext (labels mapped to integer indices)
  -> algorithm.run() generator
  -> FormalConcept objects with original labels restored
  -> ConceptLattice
  -> NetworkX graph / matplotlib drawing
```

`backend/README.md` describes a planned architecture in which algorithms emit
trace events to a FastAPI service and a React Flow/ELK.js frontend displays
them. That architecture is not implemented in this checkout. Do not invent
API routes or frontend behavior without first implementing them.

## Formal Concept Analysis model

The relation is a Boolean incidence matrix `I`:

- rows are objects `G`;
- columns are attributes `M`;
- `I[g][m]` is truthy when object `g` has attribute `m`.

The active code normalizes labels to integer indices:

- `FormalContext.objects` becomes `[0, 1, ..., n-1]`;
- `FormalContext.attributes` becomes `[0, 1, ..., m-1]`;
- `object_map` and `attribute_map` retain the original pandas index/column
  labels.

The derivation operators used by the algorithms are:

- `objects'` for an attribute set: the intersection of rows containing every
  selected attribute;
- `attributes'` for an object set: the intersection of attributes present on
  every selected object;
- attribute closure `A''`: derive objects from `A`, then derive attributes
  from those objects.

Empty intersections intentionally use the complete universe at the start:
`compute_extent([])` returns all objects and `compute_intent([])` returns all
attributes. Empty object/attribute sets therefore have normal FCA semantics.

### Ordering and concept comparison

`FormalConcept` compares concepts as lattice elements:

- `c1 <= c2` means `c1.objects ⊆ c2.objects` **and**
  `c1.attributes ⊇ c2.attributes`;
- strict comparisons use `<=` plus inequality;
- equality compares object and attribute sets, not list ordering;
- `is_incomparable()` is the negation of either direction.

This order is important: adding attributes moves downward in the concept
lattice and reduces the extent. Do not replace it with a conventional
same-direction subset comparison.

## File-by-file map

### Root files

- [`AGENTS.md`](./AGENTS.md): this guide. Keep it synchronized with the
  implementation when behavior, commands, or file roles change.
- [`.gitignore`](./.gitignore): ignores `temp/` and `testing/` by directory
  name. It does **not** currently ignore Python caches, notebook checkpoints,
  generated images, or other common build artifacts.
- [`Makefile`](./Makefile): the entry point for running anything. Targets:
  `install`, `run` (build + serve), `serve`, `dev` (backend + Vite), `build`,
  `test`, `test-backend`, `test-frontend`, `lint`, `check`, `regen`, `clean`,
  `clean-all`; `make` alone prints them. `PORT` and `VITE_PORT` are
  overridable. Three things to know before editing it: `.ONESHELL:` is set, so
  every `cd` must be wrapped in a subshell or it leaks into the following
  lines; Python dependencies are read out of `pyproject.toml` with `tomllib`
  rather than listed again, so that list stays the single source of truth; and
  `dev` passes `FCA_API_URL` to Vite so a non-default `PORT` does not leave the
  proxy pointing at `:8000`. It is a convenience wrapper -- every target maps
  to a command documented in this file, and none of them is required.
- [`app.py`](./app.py): the deployment entrypoint. It inserts `backend/` into
  `sys.path` and re-exports `api.main:app`, so `uvicorn app:app` works from
  the repository root and Vercel has a single module to build the function
  from. It configures nothing else: serving the frontend is `api.main`'s job.
- [`vercel.json`](./vercel.json): the whole deployment. `buildCommand` builds
  the frontend; `functions["app.py"]` bundles `backend/`, `data/` and
  `frontend/dist` with `includeFiles` and allows 60 s. `includeFiles` must be
  **one** glob string -- an array is rejected -- hence the brace group.
- [`.vercelignore`](./.vercelignore): what never reaches the bundle (tests,
  notebooks, `.venv`, `papers/`, `presentation/`). `docs/` and
  `frontend/src/test/` must stay: tsconfig compiles the tests and they import
  the golden traces, so excluding them breaks `tsc --noEmit` in the build. It
  filters the upload, not
  files the build creates, which is why `frontend/node_modules` is excluded
  from `includeFiles` by being outside its patterns rather than listed here.
- [`cleanup.py`](./cleanup.py): standalone cleanup utility. It recursively
  walks from the repository root, skips `.git`, virtual environments, and
  `node_modules`, removes directories named like `__pycache__`, `.pytest_cache`,
  `build`, `dist`, `logs`, etc., and removes `*.pyc`, `*.pyo`, `*.log`, and
  `.coverage`. It prints every removal and a final count. It is destructive
  within its explicit allowlist; do not broaden its patterns casually.
- [`README.md`](./README.md): the user-facing description -- what the tool
  does, how to run it, the size story, the layout measurements, and the
  repository layout. Keep its claims true; its numbers were measured.

### Models

- [`backend/models/__init__.py`](./backend/models/__init__.py): public model
  exports. Import `FormalContext` and `FormalConcept` from `models` when
  running with `backend` on the import path.
- [`backend/models/concept.py`](./backend/models/concept.py): `FormalConcept`
  stores `objects` and `attributes` lists without validation or copying.
  Equality and ordering treat them as sets. It has no `__repr__`, hashing, or
  serialization. Preserve the set semantics when adding behavior.
- [`backend/models/context.py`](./backend/models/context.py):
  `FormalContext(objects, attributes, relations)` stores the incidence matrix,
  computes `shape`, and immediately replaces the public object/attribute
  sequences with integer ranges while retaining maps to original labels.
  `from_csv(path)` calls `pandas.read_csv(..., index_col=0)`;
  `from_pandas(df)` uses the DataFrame index and columns and converts
  `to_numpy().tolist()`. `save()` is an unimplemented placeholder. Inputs are
  not shape-checked, coerced to bool, or copied defensively.

### Algorithms

- [`backend/algorithms/__init__.py`](./backend/algorithms/__init__.py):
  exports `NextClosure`, `CloseByOne`, and `InClose` through `__all__`.
- [`backend/algorithms/base.py`](./backend/algorithms/base.py):
  `BaseAlgorithm` owns a context and an unused `concepts` list. Its `_step()`
  and `run()` are placeholders; `events(detail=False)` raises
  `NotImplementedError` and is the hook every concrete algorithm implements.
  `closure_with_extent(A)` returns `(A', A'')` in one pass (the extent that
  `closure_of_attributes` computes and throws away), `_concepts_from_events()`
  maps an `events(detail=False)` stream back to labelled `FormalConcept`s, and
  `format_objects`/`format_attributes`/`object_label`/`attribute_label` render
  original labels **for explanation text only** -- all computation stays on
  integer indices. `derive_objects(m)` and
  `derive_attributes(g)` scan the normalized relation. `intersection()` is a
  list-preserving helper; `is_subset()` converts both operands to sets.
  `closure_of_attributes()` computes `A''`; `compute_extent()` and
  `compute_intent()` implement one derivation each; `remap_concept()` computes
  an extent from an integer intent and restores original labels. These methods
  currently use linear list intersections, so performance is deliberately
  simple rather than optimized.
- [`backend/algorithms/nextclosure.py`](./backend/algorithms/nextclosure.py):
  `NextClosure.events(detail)` scans attributes in reverse lectic order, creates
  a candidate prefix plus one attribute, closes it, and accepts it only when the
  closure does not alter the prefix before that attribute. It yields the closure
  of the empty intent first, then the next closed intent until it equals all
  attributes or no candidate exists. `run()` is a thin wrapper over
  `events(detail=False)`. Both are generators; never call `len(algo.run())`
  without materializing it.
- [`backend/algorithms/closebyone.py`](./backend/algorithms/closebyone.py):
  `CloseByOne._events(intent, start, depth, detail)` recursively tests attributes
  from `start`, closes `intent + [i]`, and applies the canonical-prefix test
  `A[:i] == C[:i]` expressed through `intersection`. It emits the concept
  immediately when a candidate passes, then descends. It relies on attributes
  being normalized, ordered integers.
- [`backend/algorithms/inclose.py`](./backend/algorithms/inclose.py):
  `InClose._events(extent, intent, start, depth, detail)` recursively intersects
  the current extent with each candidate attribute extent. Attributes that do not
  reduce the extent are appended directly (`absorbed`); reducing candidates are
  accepted only if no earlier unselected attribute contains the new extent. An
  empty new extent emits the full attribute list; otherwise recursion continues
  and the concept is emitted **after** the descent. Be careful with mutable
  `intent.append(i)`: the descent completing the parent's intent is exactly why
  the concept trails its candidate, and it is the algorithm's state-sharing
  behavior. Intents are sorted before being emitted (In-Close builds them out of
  order), so `run()` now returns each concept's attributes in index order; the
  concept sets and discovery order are unchanged.

- [`backend/algorithms/lcm.py`](./backend/algorithms/lcm.py): `LCM` (Uno,
  Kiyomi & Arimura 2004). Its prefix-preserving closure extension test *is*
  Close-by-One's canonicity test, so it builds the same tree and emits the same
  concepts in the same order -- `test_metrics.py` pins that equality, and the
  registry description says it out loud. What differs is the cost of a node:
  `_closure_of` reads a whole intent off one sweep of an extent (occurrence
  deliver) instead of deriving each attribute, and candidates are filtered out
  of the current extent rather than closed from the whole object set (the
  conditional database). That is worth ~6x the work of Close-by-One on the
  40x20 benchmark. Do not "simplify" it back into calls to
  `closure_with_extent`: that would delete the entire point of the file.
- [`backend/algorithms/cost.py`](./backend/algorithms/cost.py): the `Cost`
  tally every algorithm carries on `self.cost`. `cells` (relation lookups) and
  `list_ops` (elements walked by set operations) sum to `work`, the one number
  comparable across algorithms; `closures` counts *full* closures, which is why
  In-Close reports 1. Counters must stay independent of `detail`, so never
  charge explanation-building to them -- `closebyone.py` keeps the free
  `intersection` for exactly that reason, and `test_metrics.py` checks it.

All four implement `events(detail=False) -> Iterator[ConceptEvent]` as the
single source of truth, with `run()` a thin wrapper that remaps to labels, so the
trace and the plain concept stream cannot drift (pinned by
`backend/tests/test_events.py`). With `detail=True` they additionally emit a
`CandidateEvent` per tested attribute, carrying an `outcome`
(`accepted` / `rejected` / `absorbed`) and a plain-language `reason` using
original labels. All four return labeled `FormalConcept` objects from `run()`, but
their output order is algorithm-specific (LCM's matches Close-by-One's exactly). Compare concept collections using
canonical sets of `(frozenset(objects), frozenset(attributes))`, as shown in
the research scripts, rather than comparing lists.

### Graphing

- [`backend/graphing/concept_lattice.py`](./backend/graphing/concept_lattice.py):
  `ConceptLattice` wraps a `networkx.DiGraph`. It is constructed empty --
  `ConceptLattice()` -- and filled by `build(concepts)`, which sorts concepts by
  descending extent size, inserts the first as the top node, incrementally
  inserts the rest, validates node/concept counts and acyclicity, and
  finalizes compact object storage.

  **This class is not used by the tracing or API path.** `backend/tracing/
  lattice_builder.py` is, and the two are deliberately separate; see the
  tracing section below for why.
  
  Each node initially has:
  - `objects`: the complete extent;
  - `attributes_delta`: attributes contributed at that node;
  - `level`: insertion-derived lattice level.

  `finalize_object_storage()` computes `objects_delta` by subtracting direct
  child extents, deletes complete `objects`, and sets `finalized=True`.
  After finalization, full object sets are reconstructed from descendants and
  full attribute sets from ancestors. Public helpers include
  `get_parents`, `get_children`, `get_siblings`, `get_node_attributes`,
  `get_node_objects`, `get_node_label`, `get_full_attributes`,
  `get_full_objects`, and `get_concept`.

  `add_concept()` refuses changes after finalization, suppresses duplicates,
  finds immediate parents using the concept order, redirects child edges, and
  stores only attribute deltas. `build([])` raises `ValueError`.
  `_validate()` assumes the input order after sorting corresponds to node
  insertion order. Any changes to sorting or edge insertion must preserve
  concept reconstruction and the DAG invariant.

  `draw()` uses `networkx.multipartite_layout` grouped by `level`, flips the
  vertical coordinate so the top is visually higher, labels nodes with stored
  object/attribute deltas, and renders using matplotlib. It does not save or
  return a figure explicitly.
  `concept_lattice.py` is the only module in `backend/graphing/`; the older
  `hasse_diagram.py` skeleton has been removed.

### Tracing (feeds the web visualiser)

- [`backend/tracing/events.py`](./backend/tracing/events.py): internal
  (non-Pydantic) `ConceptEvent` / `CandidateEvent` dataclasses in integer
  indices, the hand-off from `algorithms/` to the trace generator.
- [`backend/tracing/schema.py`](./backend/tracing/schema.py): Pydantic v2 models
  for the trace contract in `PLAN.md` §3 (`Trace`, `Meta`, `Step`, `Focus`,
  `AlgoInfo`, and the `AddNode`/`AddEdge`/`RemoveEdge` op union). JSON uses
  camelCase aliases; a model validator enforces step indexing, init/done
  bookends and count consistency.
- [`backend/tracing/replay.py`](./backend/tracing/replay.py): `replay(trace,
  upto)` applies ops to a `GraphState` with strict validation (mirrors the
  frontend's future `stateAt`).
- [`backend/tracing/generator.py`](./backend/tracing/generator.py):
  `generate_trace(context, *, dataset, algorithm, granularity, max_concepts,
  max_steps, min_support, layout_mode, restricted)` is the one entry point that
  turns an algorithm into a `Trace`: `events()` -> min-support filter ->
  `LatticeBuilder` -> `Step[]` -> `Trace` with a layout. Caps are not errors;
  hitting one returns a partial trace with `meta.truncated` set and still appends
  the `done` step. `concept_steps(trace)` filters the steps where a concept
  appeared.
- [`backend/tracing/registry.py`](./backend/tracing/registry.py): api id ->
  class, display name, description, `supports_detailed`. `get(id)` raises
  `UnknownAlgorithm` (-> HTTP 404). Adding an entry here is most of adding an
  algorithm; the rest is `AlgorithmId` in `schema.py`, the explicit lists in
  `backend/tests/`, and `ALGORITHM_IDS` in `frontend/src/urlState.ts` (which
  fails to compile if it is forgotten).
- [`backend/tracing/metrics.py`](./backend/tracing/metrics.py): `compare(context)`
  benchmarks every registered algorithm and returns rows sorted by `work`,
  cheapest first. Exact counters plus a best-of-n time and a `tracemalloc` peak
  taken in a separate run, because tracing allocations halves the speed.
  Nothing is capped mid-run -- a partial enumeration is not comparable between
  algorithms, so a context over `BENCHMARK_MAX_CONCEPTS` (1000) raises
  `TooLarge` and the route turns that into an answer rather than an error.
- [`backend/tracing/messages.py`](./backend/tracing/messages.py): the sentence
  shown at each step, written with original labels and abbreviated past
  `LABEL_LIMIT` (8) entries.
- [`backend/tracing/layout.py`](./backend/tracing/layout.py): diagram positions,
  computed **once on the final lattice** and shipped in `Trace.layout` so that
  stepping only reveals nodes instead of moving them. `y` is longest-path depth
  (`depths()`); `x` is either the FCA additive line diagram (default: attribute
  vectors summed over the intent, then nodes in a layer pushed apart to
  `MIN_GAP`) or generic barycentre sweeps (`"layered"`). `count_crossings()` and
  `minimum_separation()` exist so tests can assert layout quality. Measured:
  additive beats layered on crossings, and the spreading step is what stops
  distinct concepts being drawn on top of each other.
- [`backend/tracing/context_tools.py`](./backend/tracing/context_tools.py):
  the gate every context passes through. `validate_frame()` / `parse_csv()`
  (non-empty, <= 200 objects x 50 attributes, unique labels, 0/1 cells) raise
  `ContextError` (-> HTTP 422) with user-facing text; `restrict()` builds a
  sub-context from chosen rows/columns *before* `FormalContext.from_pandas`;
  `above_support()` is the iceberg (minimum-support) filter, an order filter of
  the lattice; `count_concepts()` is the pre-flight estimate that stops at a cap.
  Limits live here: `DEFAULT_MAX_CONCEPTS = 500`, `HARD_MAX_CONCEPTS = 2000`.
- [`backend/scripts/make_solar_dataset.py`](./backend/scripts/make_solar_dataset.py):
  writes `data/fca_solar_system.csv` from a table of real measurements plus the
  thresholds that scale them. It is the dataset's provenance: the CSV is an
  artefact of it, pinned by `test_solar_dataset.py`.
- [`backend/scripts/make_basket_dataset.py`](./backend/scripts/make_basket_dataset.py):
  writes `data/fca_shopping_baskets.csv` from sixteen hand-written baskets. It
  is **constructed, not collected**: say so wherever it is used. Its job is the
  one the solar dataset cannot do -- objects are transactions, so intents are
  closed itemsets and minimum support is the frequent-itemset problem. Pinned
  by `test_basket_dataset.py`.
- [`backend/scripts/make_example_traces.py`](./backend/scripts/make_example_traces.py):
  regenerates the golden traces in `docs/examples/`; `test_generator.py` checks
  they are not stale.
- [`backend/tracing/lattice_builder.py`](./backend/tracing/lattice_builder.py):
  `LatticeBuilder.add(extent, intent) -> StepDelta` maintains the Hasse diagram
  for concepts arriving in **any order** and reports the added/removed edges.
  Ids are discovery order; edges are `(parent, child)`. Deliberately separate
  from `ConceptLattice`: `ConceptLattice.add_concept` only searches the parents'
  children for new subconcepts and stores attribute deltas relative to the
  parents at insertion time, so it is only correct for NextClosure order or
  extent-size-sorted input (its constructor sorts). It yields a wrong Hasse
  diagram for Close-by-One / In-Close order and for random permutations. Do not
  use it for step-by-step traces.
- `docs/examples/*.json`, `docs/trace-format.md`: `tiny_trace.json` is the
  hand-checked fixture (3×3 context, 6 concepts, one in-between insertion); the
  `airlines_*` files are golden traces produced by the generator script, used
  both as regression fixtures and as the frontend's offline data.
  Note: NextClosure traces never contain `remove_edge` (lectic order visits
  superconcepts first); Close-by-One and In-Close traces do.
- The frontend consumes these traces; see the frontend section below.

### API (`backend/api/`, run with uvicorn)

- [`backend/api/main.py`](./backend/api/main.py): the FastAPI app
  (`api.main:app`). Mounts the routers under `/api`, turns the domain
  exceptions into status codes in one place (`ContextError` -> 422,
  `NotFound` -> 404, `UnknownAlgorithm` -> 404), allows localhost CORS, and
  serves the built frontend from `FCA_FRONTEND_DIST` (default
  `frontend/dist`) when it exists. `GET /api/health` and `GET /api/limits`
  live here; `/api/limits` publishes the caps so the UI never hardcodes them.
- [`backend/api/schemas.py`](./backend/api/schemas.py): request/response bodies
  (camelCase, like the trace). `ContextRef` selects a `dataset` or an `upload`;
  `Selection` adds the sub-context (`objects`/`attributes`, `None` = keep all)
  and `minSupport`.
- [`backend/api/services/contexts.py`](./backend/api/services/contexts.py):
  `resolve()` is the single path every route takes to get a context -- load,
  validate, restrict. Datasets are cached by file mtime; uploads are kept **in
  memory only**, keyed by content hash, capped at `UPLOAD_CACHE_SIZE`, and a
  missing one returns 404 telling the user to upload again. `load_dataset()`
  refuses ids containing a separator or `..`.
- [`backend/api/routes/`](./backend/api/routes/): `datasets.py`
  (`/datasets`, `/datasets/{id}`, `POST /contexts`, `/contexts/{id}`),
  `algorithms.py` (`/algorithms`), `trace.py` (`POST /estimate`,
  `POST /trace`, `POST /metrics`, all LRU-cached on a normalised request key).
  `/metrics` is a benchmark and takes about a second, so the UI only calls it
  when asked. It ignores `minSupport` by design: that filter runs after
  enumeration and cannot change how hard an algorithm worked.
- [`backend/scripts/export_openapi.py`](./backend/scripts/export_openapi.py):
  writes the committed `docs/openapi.json`, which the frontend generates its
  TypeScript types from. `test_api.py` fails if it is stale.

Run it from the repository root:

```bash
uvicorn api.main:app --app-dir backend --reload --port 8000
```

### Entrypoints and experiments

- [`backend/main.py`](./backend/main.py): current demo entrypoint. It selects
  the TkAgg matplotlib backend, loads `data/fca_airlines.csv` with a
  repository-root-relative path, builds a `FormalContext`, enumerates
  `NextClosure` with a 1 ms display delay, builds a `ConceptLattice`, prints
  node/edge counts, and calls `draw()`. The commented benchmark line can
  switch to the 20x12 dataset. It imports with `from algorithms import *`,
  which is convenient but should be replaced with explicit imports if this
  becomes production code. Running it requires both correct `PYTHONPATH` and a
  display; its import path and data path currently make “run from root” and
  “run from backend” disagree, so resolve that deliberately rather than
  papering over one symptom.
- [`backend/README.md`](./backend/README.md): the original architecture sketch,
  which named React Flow and ELK.js. Neither was used -- layout is computed in
  Python and shipped in the trace. Treat this file as history, not contract.
- [`frontend/README.md`](./frontend/README.md): how to run and build the
  frontend, its scripts, and the two invariants below.

### Frontend (`frontend/`, Vite + React + TypeScript)

Runtime dependencies are React and React DOM, and nothing else: no graph
library, no state library, no CSS framework. The bundle is ~79 kB gzipped. Do
not add one of those without a reason the existing code cannot meet -- the app
draws circles and lines at coordinates the backend already computed.

- `src/api/schema.d.ts` is **generated** from `docs/openapi.json` by
  `npm run gen:types`. Never hand-edit it. After changing a backend schema:
  `python3 backend/scripts/export_openapi.py` then `npm run gen:types`.
- `src/api/client.ts`, `useQuery.ts`: the typed client and a ~50-line cache
  with a stale-response guard. `clearQueryCache()` exists for tests.
- `src/state/store.tsx`: one `useReducer` behind context. `stepIndex` is
  `number | null`, where **`null` means "the end"**: changing any setting parks
  the view there, so the lattice someone just asked for is on screen whole the
  moment its trace arrives, with no frame at step 0 and nothing to resolve in
  an effect. Pressing play rewinds to 0 and builds it. `resolveStep()` turns it
  into a number against the trace being rendered. **The store holds no
  copy of the trace's length.** Actions that move the step index
  (`goTo`, `step`, `last`, `nextConcept`, `setPlaying`) carry `stepCount`,
  which the component reads from the trace it is rendering. An earlier version
  copied it into the store and the copy could lag the trace on screen, leaving
  the transport disabled. Do not reintroduce the copy.
- `src/stepping/stateAt.ts`: `createStepper(trace)` replays ops with a
  checkpoint every 25 steps. It is the TypeScript mirror of
  `backend/tracing/replay.py`; change one, change the other.
- `src/lattice/`: `LatticeCanvas.tsx` (SVG, pan/zoom, node states, ghost edges
  for `focus.removedEdges`), `graph.ts` (adjacency, reduced labelling),
  `exportImage.ts` (SVG/PNG/JSON export; it reads the page's own CSS rules
  back out of `document.styleSheets` rather than duplicating them).
  Highlighting a concept keeps `above` and `below` apart rather than using
  their union, because reduced labelling reads in opposite directions: an
  attribute belongs to the highlighted intent exactly when its label sits on
  that concept **or above**, and an object belongs to the extent exactly when
  its label sits on it **or below**. So attribute labels dim against `above`
  and object labels against `below`, which makes the lit labels exactly the
  extent and intent the side panel lists. Dimming both against the union would
  light an object labelled on an ancestor, which is not in the extent.
  `highlight.test.ts` pins that equality over every golden trace.
- `src/components/`: `SourcePanel` (dataset, upload, sub-context, min support,
  live estimate), `Controls`, `Explanation`, `ConceptDetails`, `ContextTable`,
  `Tooltip`, `InfoNote`, `CostPanel`. `CostPanel` is the algorithm comparison
  in the right-hand column; it fetches nothing until "measure" is clicked,
  because the endpoint behind it is a benchmark. `InfoNote` is the circled i in the left panel: it
  opens on hover **and** focus, and its card is `position: fixed`, placed from
  the marker's own rect. Both halves of that matter. It was a `<details>`
  first, and expanding it reflowed the column, so the control you were reading
  about moved out from under the pointer; and `.left` has `overflow-y: auto`,
  which would clip an absolutely positioned card at the panel's edge. The
  class is `info-note`, not `info`, because `.notice.info` already exists.
- `src/styles.css`: one stylesheet driven by custom properties; light and dark
  are the same rules with a different variable set. The layout models a
  specimen on a lit stage, and four surfaces ordered by elevation do the work:
  `--stage` (the canvas, deepest and coolest, with an inset shadow),
  `--shell`, `--panel` (panels, header, transport; `--panel-read` for the
  right-hand readout) and `--raised` (inputs, cards, toolbars). Keep new
  surfaces on that ladder rather than inventing a fifth colour, keep blue for
  things you can act on, and do not reintroduce `text-transform: uppercase` on
  labels -- thirteen shouting ALL-CAPS headings were the loudest problem the
  design pass fixed.
- `src/urlState.ts`: query-string state, so a view is a shareable link.
  `ALGORITHM_IDS` there must list every `AlgorithmId`; a type-level `Covers`
  check breaks the build if it does not. An earlier hardcoded list fell behind
  the API and silently dropped `lcm` from links, opening the wrong algorithm
  with no error.
- `eslint.config.js`: small on purpose. `tsc` catches most things; what it
  cannot catch is an incomplete hook dependency list, which has caused a real
  bug here. `react-hooks/exhaustive-deps` is an error and `npm run build` runs
  it.
- Tests (`npm test`, Vitest + Testing Library): `stateAt.test.ts`,
  `graph.test.ts`, `store.test.ts`, `urlState.test.ts`,
  `exportImage.test.ts`, and `App.test.tsx`, which drives the real component
  tree against the golden traces in `docs/examples/`.

### Notebooks and legacy prototypes

These are exploratory artifacts, not reliable library tests. Preserve their
historical value, but do not use them as the source of truth for the active
`backend/models` and `backend/algorithms` APIs without updating them.

- [`backend/notebooks/analysis.ipynb`](./backend/notebooks/analysis.ipynb):
  early benchmark notebook. It imports third-party `fcapy` APIs as well as
  local `NextClosure`/`CloseByOne`, loads the three benchmark CSVs, preprocesses
  the first column as `object_id`, runs timing comparisons, and plots a
  logarithmic algorithm comparison. Several imports and call shapes target an
  older API.
- [`backend/notebooks/cbo.ipynb`](./backend/notebooks/cbo.ipynb): notebook
  version of the three-algorithm comparison on the 40x20 benchmark. It
  canonicalizes generated concepts into frozenset pairs and prints equality
  comparisons between NextClosure, CloseByOne, and InClose.
- [`backend/notebooks/courses.ipynb`](./backend/notebooks/courses.ipynb):
  synthetic 10-object/20-attribute context with a hard-coded NumPy matrix.
  It imports `NextClosure, Context` from the old `nextclosure.py` prototype,
  runs a few cells, and prints concepts. It does not use
  `models.FormalContext`.
- [`backend/notebooks/inclose.ipynb`](./backend/notebooks/inclose.ipynb):
  benchmark of the external `fca` package's `Context.get_concepts()` on the
  20x12 CSV. It is not a benchmark of the active local `InClose`.
- [`backend/notebooks/course.py`](./backend/notebooks/course.py): old script
  containing a 10x20 NumPy context and imports of the obsolete `Context`
  symbol from `algorithms.nextclosure`; it will not work against the current
  module without refactoring.
- [`backend/notebooks/nextclos.py`](./backend/notebooks/nextclos.py):
  self-contained predecessor implementation. It defines its own dataclass
  `Context`, `Concept`, and `NextClosure`, including preparation, derivation,
  closure, remapping, and a hard-coded five-airline example. Its `run()`
  prints concepts and returns nothing; it is separate from the active
  generator implementation.
- [`backend/resch.ipynb`](./backend/resch.ipynb): untracked research notebook
  based on the active `algorithms` and `models` packages. It loads the
  airline context, runs each local algorithm, canonicalizes outputs, and
  compares their concept sets; later cells build a lattice and inspect graph
  behavior. Treat it as local research unless explicitly added to version
  control.

### Testing and temporary experiments

- [`backend/tests/`](./backend/tests/): the **real** pytest suite (run
  `python3 -m pytest` from the repo root; pytest is configured in
  `pyproject.toml` with `pythonpath = ["backend"]`). Not to be confused with the
  gitignored `backend/testing/`. Contents: `helpers.py` (data-dir path helper,
  `load_context`, `context_from_matrix`, `canonical`), `reference.py`
  (independent brute-force concept enumerator), `test_concept_order.py`,
  `test_algorithms_bruteforce.py` (50 seeded random + edge-case contexts, and
  airlines/20x12, for all three algorithms), `test_algorithms_agree.py`
  (cross-algorithm agreement, pinned concept counts, first-concept-is-top,
  closed-pair validity), `test_smoke.py`, `test_lattice_builder.py` (builder vs
  an independent transitive-reduction reference, for every algorithm's order and
  random permutations), `test_schema.py` (schema + `tiny_trace.json`),
  `test_events.py` (events-vs-run equality, candidate bookkeeping),
  `test_context_tools.py` (validation, sub-contexts, iceberg, estimates),
  `test_solar_dataset.py` (that CSV still follows from the measurements, the
  ordinal scales still nest, the attribute concepts still match the
  astronomy),
  `test_basket_dataset.py` (that CSV still follows from the baskets, the
  product implications still nest, intents really are closed itemsets, and the
  support profile the minimum-support demo relies on),
  `test_metrics.py` (counters exact, reproducible and independent of
  granularity; LCM searches exactly like Close-by-One and pays less; the
  `work` ordering agrees with the clock on the 40x20 benchmark),
  `test_layout.py` (positions, separation, crossings),
  `test_generator.py` (traces, truncation, golden files),
  `test_api.py` (every route via `fastapi.testclient`, plus the static/SPA
  layer against a stand-in dist built in a tmpdir),
  `test_stepping.py` (Next-then-Back equality, monotone growth, node identity
  and rejection reasons, over every dataset x algorithm x granularity a user
  can pick). The 100x50 dataset is used only where a cap must be shown to
  work.
- [`backend/testing/test_algo_correctness.py`](./backend/testing/test_algo_correctness.py):
  older benchmark/correctness script intended to compare algorithms. It calls
  obsolete APIs (`algo.prepare`, constructorless algorithms, and `len` on
  results) and is not currently aligned with the active generator design.
- [`backend/testing/test_library.py`](./backend/testing/test_library.py):
  older external-library benchmark using `fca.api_models.Context`; it is not
  a pytest test despite its name.
- [`backend/testing/test.py`](./backend/testing/test.py): empty/near-empty
  experimental test placeholder.
- [`backend/testing/see.py`](./backend/testing/see.py): currently empty.
- [`backend/temp/gviz.py`](./backend/temp/gviz.py): Graphviz experiment that
  creates a four-node illustrative graph and repeatedly renders
  `hasse_diagram.png` with `view=True`; it is not connected to
  `ConceptLattice` and may require the Graphviz executable and a GUI.

## Data files

All CSVs are comma-separated Boolean incidence tables with the first column
being the object identifier and the remaining columns attributes. The active
loader uses `index_col=0`, so keep that leading identifier column.

- [`data/fca_airlines.csv`](./data/fca_airlines.csv): 5 airlines × 9
  attributes, the default demo. Labels include `Air_Canada`, `Europe`, and
  the source spelling `Carribean`.
- [`data/fca_solar_system.csv`](./data/fca_solar_system.csv): 13 bodies × 18
  attributes, 60 concepts, the real-data example with structure. Objects are
  the eight planets and the five IAU dwarf planets; most columns are **ordinal
  scales** (`Radius_over_1000km` ⊃ `_3000km` ⊃ `_10000km` ⊃ `_30000km` ⊃
  `_60000km`, and likewise for distance and moon count), so the lattice
  contains long chains rather than only a wide middle. Generated, not
  hand-written: the measurements live in
  [`backend/scripts/make_solar_dataset.py`](./backend/scripts/make_solar_dataset.py)
  and `backend/tests/test_solar_dataset.py` fails if the CSV and the script
  disagree, so edit the script and re-run it rather than editing the CSV.
- [`data/fca_shopping_baskets.csv`](./data/fca_shopping_baskets.csv): 16
  baskets × 17 products, 58 concepts, the market-basket reading of a context:
  objects are receipts, so an intent is a **closed itemset** and `|extent|` is
  its support. Built around three product implications (`Jam` → `Butter` →
  `Bread`, `Parmesan` → `Pasta` → `Pasta_sauce`, `Beer` → `Crisps`), which
  give the lattice chains and give In-Close something to absorb. Concepts by
  minimum support: 57, 42, 24, 13, 5 for k = 1..5. Synthetic; the baskets live
  in [`backend/scripts/make_basket_dataset.py`](./backend/scripts/make_basket_dataset.py)
  and `backend/tests/test_basket_dataset.py` fails if the CSV and the script
  disagree, so edit the script and re-run it rather than editing the CSV.
- [`data/fca_benchmark_20x12.csv`](./data/fca_benchmark_20x12.csv): 20
  objects × 12 generated attributes.
- [`data/fca_benchmark_40x20.csv`](./data/fca_benchmark_40x20.csv): 40
  objects × 20 generated attributes.
- [`data/fca_benchmark_100x50.csv`](./data/fca_benchmark_100x50.csv): 100
  objects × 50 generated attributes. Concept enumeration can grow
  exponentially; do not use it casually in an interactive run.

Do not silently rename labels, transpose matrices, or change the index-column
convention. If accepting a new input format, add explicit normalization and
tests rather than changing `from_csv` semantics invisibly.

## Running and validating changes

A `.venv/` at the repository root is the working environment; activate it
first (`source .venv/bin/activate`). Without it, `pytest`, `fastapi` and `ruff`
are missing and the suite fails at collection. The core runtime imports pandas,
NetworkX and Pydantic; FastAPI and uvicorn for the API; matplotlib only for the
old demo. NumPy, Graphviz, `fcapy` and `fca` are used only by
experiments/prototypes.

To run the whole thing, `make run` (or, by hand):

```bash
cd frontend && npm install && npm run build && cd ..
uvicorn api.main:app --app-dir backend --port 8000     # serves API + frontend
```

From the repository root, the safest import setup for the old demo is:

```bash
PYTHONPATH=backend python3 -m backend.main
```

However, `backend/main.py` currently reads `data/...` relative to the current
working directory and selects `TkAgg`, so a headless environment may fail at
the display step. For algorithm-only work, use a small script or an interactive
session with `PYTHONPATH=backend` and avoid `draw()`.

Run the test suite from the repository root (no GUI required):

```bash
source .venv/bin/activate
python3 -m pytest        # 893 tests
ruff check backend       # the configured gate; `ruff format` is NOT used here,
                         # the repository has never been formatted with it
```

The frontend has its own suite:

```bash
cd frontend
npm test                 # 127 tests, Vitest
npm run build            # tsc --noEmit && eslint src && vite build
```

Note that building the frontend changes backend behaviour: once
`frontend/dist` exists, `api.main` mounts it and serves app routes at `/`.
`/api/*` is unaffected -- unknown API paths stay a JSON 404 -- but a test that
asserts a status code for a non-`/api` path will see a different answer
depending on whether `dist` is present. `test_api.py` builds a stand-in dist in
a tmpdir for that reason.

Useful focused checks:

```bash
python3 -m compileall backend cleanup.py
PYTHONPATH=backend python3 - <<'PY'
import pandas as pd
from algorithms import NextClosure, CloseByOne, InClose
from models import FormalContext

context = FormalContext.from_pandas(
    pd.read_csv("data/fca_airlines.csv", index_col=0)
)
for algorithm_type in (NextClosure, CloseByOne, InClose):
    concepts = list(algorithm_type(context).run())
    print(algorithm_type.__name__, len(concepts))
PY
```

When comparing algorithms, compare canonical concept sets, not generator
identity or enumeration order:

```python
{
    (frozenset(concept.objects), frozenset(concept.attributes))
    for concept in concepts
}
```

The existing files under `backend/testing/` are stale scripts rather than a
working test suite. If fixing them, first migrate them to the current
constructor and generator APIs, then use a real test runner and include
cross-algorithm canonical-set checks on the small datasets.

## Coding rules and invariants

1. Keep the integer-index normalization boundary in `FormalContext`. Algorithms
   should operate on integer indices and only expose original labels through
   `remap_concept()`.
2. Preserve generator laziness. Algorithm `run()` methods must yield concepts
   incrementally so callers can observe progress or stop early.
3. Do not mutate a caller's DataFrame, object labels, or relation matrix
   unexpectedly. Existing code does not fully enforce this, so make any
   strengthening explicit and test it.
4. Maintain set-based concept semantics even if storage remains lists.
5. Keep attribute order stable. NextClosure and Close-by-One canonical tests
   depend on integer attribute ordering.
6. If changing lattice insertion, validate node count, reconstructed extents
   and intents, and acyclicity. Test both duplicate concepts and concepts with
   multiple parents.
7. Prefer explicit imports in new code. Existing absolute imports such as
   `from models...` are a consequence of the current non-installed
   `backend`-on-`sys.path` layout.
8. Avoid adding dependencies without a manifest. If a dependency becomes
   required, add an appropriate dependency declaration and update this guide.
9. Keep experimental notebooks and old prototypes separate from the active
   implementation unless deliberately migrating them.
10. Do not claim FastAPI, React, ELK, Graphviz, or external FCA-library
    support is active merely because a README or notebook mentions it.

## Known gaps and likely maintenance work

The following are real implementation gaps, not instructions to fix them
unasked:

- `FormalContext.save()` is a placeholder.
- `BaseAlgorithm._step()` and `BaseAlgorithm.run()` are placeholders intended
  for an abstract base but are not abstract methods. Every concrete algorithm
  overrides `events()` and inherits a working `run()`, so these are dead.
- `models/` still does not validate input dimensions or coerce cells to bool.
  Everything reaching the API does go through `tracing/context_tools.py`, which
  validates; a `FormalContext` built directly in a script does not.
- There is no packaging or dependency pinning (`pyproject.toml` lists unpinned
  dependencies and is not a package definition), no CLI, and no CI. The web
  server exists (`backend/api/`), and `vercel.json` deploys it as one
  serverless function; `pyproject.toml` carries `[tool.vercel] entrypoint`.
- The matplotlib demo (`backend/main.py`) has inconsistent import/data path
  assumptions and needs a GUI backend. The web app replaces it for most
  purposes but the demo is the owner's, so leave it alone unless asked.
- Existing benchmark scripts under `backend/testing/` target obsolete APIs.

Address gaps surgically when requested; do not rewrite the research project
into a framework as an incidental cleanup.

## Change checklist

Before editing:

- Read the relevant model, algorithm, and graphing files together.
- Check `git status` and preserve unrelated worktree changes.
- Decide whether the change belongs to active code or an exploratory artifact.

After editing:

- Run `python3 -m compileall` or the narrowest applicable check.
- Materialize and compare algorithm outputs on `fca_airlines.csv` when
  touching closure logic.
- Validate lattice reconstruction and DAG invariants when touching graphing.
- Check paths from the intended working directory and avoid GUI-only
  validation in headless environments.
- After changing anything the API exposes, regenerate the committed artifacts
  or their freshness tests will fail:
  `python3 backend/scripts/export_openapi.py` (then `npm run gen:types` in
  `frontend/`) and `python3 backend/scripts/make_example_traces.py`.
- Run the frontend suite too when touching `tracing/` -- the golden traces in
  `docs/examples/` are its fixtures.
- Update this guide if file roles, commands, public APIs, or invariants change.

A note on commits in this repository: `backend/main.py` carries the owner's
uncommitted edits. Stage explicit paths. `git add -A` has swept it into a
commit here before.
