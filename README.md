# Concept lattice, built step by step

A teaching tool for Formal Concept Analysis. Pick a context and an algorithm,
press Next, and watch the concept lattice get built one concept at a time —
with the reason each concept was found, or rejected, written out in words.

Four algorithms are implemented and instrumented: **NextClosure** (Ganter 1984),
**Close-by-One** (Kuznetsov 1993), **In-Close** (Andrews 2009) and **LCM**
(Uno, Kiyomi & Arimura 2004). They agree on the concepts and disagree,
interestingly, on the order they find them in — which is the thing this makes
visible.

```text
CSV  ─▶  FormalContext  ─▶  algorithm.events()  ─▶  Trace (JSON)  ─▶  browser
         integer indices    every decision,         steps + ops +     replays
                            not just results        final layout      the steps
```

## Running it

```bash
make run        # → http://localhost:8000
```

That is the whole thing: it creates the virtualenv, installs both sets of
dependencies, builds the frontend and serves everything from one process. Run
`make` on its own to see the rest.

| | |
|---|---|
| `make run` | build the frontend, then serve it all on `:8000` |
| `make dev` | backend and Vite together, both with hot reload |
| `make test` | both test suites |
| `make check` | lint and test everything |
| `make regen` | rebuild `docs/openapi.json`, the TS types and the golden traces |
| `make clean` | caches and `frontend/dist`; `clean-all` also drops `.venv` |

`PORT` and `VITE_PORT` override the defaults (`make run PORT=9000`).

<details>
<summary>Without make</summary>

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install pandas networkx "pydantic>=2" fastapi "uvicorn[standard]" pytest httpx ruff matplotlib

cd frontend && npm install && npm run build && cd ..

uvicorn api.main:app --app-dir backend --port 8000
```

For frontend work, run Vite alongside it — it proxies `/api` to port 8000:

```bash
cd frontend && npm run dev     # http://localhost:5173
```
</details>

Without a built `frontend/dist`, the backend still serves the API on its own.

## Deploying it

The app deploys to Vercel's free tier as a **single function**: FastAPI answers
`/api/*` and serves the built frontend at `/` from the same process, which is
what `mount_frontend` in `backend/api/main.py` already does locally.

```bash
npm i -g vercel
vercel login
vercel          # preview URL
vercel --prod   # production
```

Importing the repository on vercel.com works the same way; leave the build
fields in the dashboard empty, because `vercel.json` sets them.

Three files are all the configuration there is:

| | |
|---|---|
| `app.py` | the entrypoint: puts `backend/` on `sys.path`, re-exports `api.main:app` |
| `vercel.json` | build command, which files the function bundles, 60 s limit |
| `.vercelignore` | keeps the virtualenv, notebooks and the deck out of the upload |

`pyproject.toml` names the entrypoint (`[tool.vercel] entrypoint = "app:app"`)
and is where the Python dependencies are installed from. The build runs
`npm ci && npm run build` in `frontend/`, so a type or lint error fails the
deployment exactly as `make check` would.

Two consequences of serverless to know about:

- **Uploaded CSVs are per-instance.** They are held in memory, never written to
  disk, so an upload can vanish between requests when a second instance starts.
  The API answers 404 and the UI asks for the file again. The bundled datasets
  are unaffected.
- **The first request after an idle period is slow**, a second or two, while
  pandas is imported. Everything after that is warm.

## What it does

**Step through the construction.** First / Back / Next / Last, a slider, and
play with an adjustable speed. Arrow keys, `Home`, `End` and `Space` work too.
Node positions are computed once on the *finished* lattice and shipped with the
trace, so stepping only ever reveals nodes — nothing moves under the cursor.

**Watch the algorithm think.** In *detailed* mode every candidate attribute the
algorithm tests becomes a step, labelled accepted, rejected or absorbed, with
the reason in plain language and original labels:

> Testing USA. Closing `{Asia_Pacific, USA}` pulls in `{Europe}`, which comes
> before USA in the attribute order. That closed set is earlier in lectic order
> and has already been visited, so the candidate is not canonical.

This is the part a finished Hasse diagram can never show, and it is where the
four algorithms visibly differ.

**Connect the table to the diagram.** The cross-table panel shows the context
itself; pinning a concept highlights its extent rows and intent columns. The
diagram uses **reduced labelling** — each attribute written once, at the highest
concept whose intent contains it, and each object once, at the lowest concept
whose extent contains it.

**Read a real lattice.** `data/fca_solar_system.csv` is the example worth
opening second: the eight planets and the five dwarf planets, described by
thresholds on real measurements — radius, distance from the sun, moon count —
plus rings, atmosphere, a solid surface, a short day and an eccentric orbit.
Because the thresholds nest, the lattice has long **chains** you can follow
down the diagram: `Radius_over_1000km`, `_3000km`, `_10000km`, `_30000km`,
`_60000km`, ending at Jupiter alone. 60 concepts in 128 edges.

No column names the gas giants, and six independent measurements land on
them anyway. Bigger than 10,000 km, beyond 5 AU, more than four moons, has
rings, has an atmosphere, a day under 24 hours: six separate facts, one
concept, the same four bodies. That coincidence is the argument for the
method, and the diagram shows it rather than the data asserting it. The numbers come from
`backend/scripts/make_solar_dataset.py`, so they can be checked rather than
trusted.

**See what support means.** `data/fca_shopping_baskets.csv` is sixteen
baskets over seventeen products, and it is the same structure read as a shop
reads it: a receipt is an object, a product is an attribute, so an intent is a
**closed itemset** and the size of its extent is that itemset's **support**.
Drag minimum support up and the lattice falls from 58 concepts to 42, 24, 13,
5 -- the frequent closed itemsets, which is the iceberg lattice. The baskets
are written rather than collected, and
`backend/scripts/make_basket_dataset.py` says so and shows exactly what is in
them; the implications behind the chains (`Jam` with `Butter` with `Bread`,
`Parmesan` with `Pasta` with `Pasta_sauce`) are deliberate.

**Compare what they cost.** The Cost panel benchmarks every algorithm on the
context in front of you. `Work` counts elementary operations — one cell of the
table read, one element of a set walked — and is exact, so it is the same
number on any machine and can go in a report. `Closures` counts full closures,
which is the measure of the search rather than its bookkeeping; In-Close shows
**1**, because it closes once at the start and then only intersects extents.

The surprise is LCM. It is the fastest row, and it searches *identically* to
Close-by-One: same candidates, same canonicity decisions, same concepts in the
same order. Its prefix-preserving extension test is Close-by-One's canonicity
test. What it changed is the price of a step — it never looks outside the
current extent, and it reads a whole closure off one sweep of those objects. On
the 40×20 benchmark that is 197,026 operations against Close-by-One's
1,154,465 — the same search, for a sixth of the price. (Those two numbers are
exact and will reproduce anywhere; the wall-clock beside them is a measurement
and moves by a factor of two between runs on this laptop, which is why the
table is sorted by work and not by time.) The FIMI winner won on data
structures, not on a better search, and the panel is where you can see that.

**Bring your own data.** Upload a CSV in the same shape as `data/` (first column
object ids, the rest 0/1 attributes). It is validated and held in memory only —
nothing is written to disk.

**Export.** The current diagram as SVG or PNG, or the whole trace as JSON.

### When the lattice is too big

Concept count is exponential in the worst case: the 100×50 benchmark has 32,669
concepts. Compute is not really the problem — readability is. 546 concepts
already means 1,814 edges and an unreadable hairball. So instead of lazy
loading, there are three honest ways to make the lattice smaller, all of which
come from the FCA literature:

- **Sub-contexts.** Switch attributes and objects off and the lattice is rebuilt
  from what is left.
- **Minimum support.** Keep only concepts whose extent has at least *k* objects.
  This is the **iceberg concept lattice** — an order filter, closed under joins,
  so what is left is still a lattice rather than an arbitrary subgraph. On the
  40×20 benchmark: 546 concepts at *k*=0, 150 at *k*=5, 21 at *k*=10.
- **Caps.** 500 concepts by default, 2,000 hard. Hitting one is not an error:
  the trace comes back partial, flagged, and the UI says so. A live estimate
  warns you before you generate anything.

## Layout

`y` is longest-path depth from the top concept. `x` is the **additive line
diagram** of Ganter and Wille — each attribute gets a vector, a concept sits at
the sum of the vectors of its intent — which is what gives a concept lattice its
characteristic parallelogram look and keeps parallel edges parallel.

Pure additive placement puts distinct concepts on top of each other, so nodes in
a layer are then pushed apart to a minimum gap. Measured on the 20×12 benchmark
(88 concepts, 234 edges):

| layout | crossings | minimum separation |
|---|---|---|
| barycentre sweeps only | 1,821 | ok |
| additive, no spreading | **1,675** | **0 — nodes overlap** |
| additive + spreading (shipped) | 1,935 | guaranteed |

The shipped layout trades 15% more crossings for never drawing two concepts in
the same place. `"layered"` (barycentre sweeps) is selectable in the UI.

On `data/fca_airlines.csv` the result has **zero** crossings and reproduces
Figure 1 of the paper in `papers/` exactly, reduced labelling included.

## Layout of the repository

```text
backend/
  models/      FormalContext, FormalConcept -- labels become integer indices here
  algorithms/  NextClosure, CloseByOne, InClose; each exposes events()
  tracing/     events -> Trace: lattice_builder, layout, messages, generator,
               schema (Pydantic), replay, context_tools (limits, iceberg)
  api/         FastAPI app: datasets, algorithms, estimate, trace
  tests/       893 tests
  graphing/    the older matplotlib lattice, used by main.py, not by the API
frontend/
  src/api/     typed client generated from docs/openapi.json
  src/stepping/  stateAt(trace, k) -- the TypeScript mirror of tracing/replay.py
  src/lattice/   SVG canvas, reduced labelling, export
  src/components/  source panel, controls, explanation, cross-table
docs/
  openapi.json, trace-format.md, examples/*.json (golden traces)
data/          six Boolean contexts, 5x9 to 100x50
scripts/       in backend/: export_openapi, make_example_traces,
               make_solar_dataset, make_basket_dataset (CSV provenance)
papers/        the FCA visualisation paper the airlines example comes from
```

Two things worth knowing before changing anything:

- **`backend/tracing/lattice_builder.py` is not `backend/graphing/concept_lattice.py`.**
  The latter only handles concepts arriving top-down, so it is correct for
  NextClosure order but wrong for Close-by-One and In-Close. The builder accepts
  concepts in any order and reports which edges to add *and remove*, which is
  what makes stepping possible.
- **`frontend/src/stepping/stateAt.ts` mirrors `backend/tracing/replay.py`.**
  Change one, change the other; the golden traces in `docs/examples/` check
  both.

## Tests

```bash
make check        # everything: ruff, eslint, tsc, 623 pytest, 85 vitest
```

or individually:

```bash
python3 -m pytest                  # 893, from the repository root
ruff check backend

cd frontend && npm test            # 127, Vitest
npm run build                      # tsc --noEmit && eslint && vite build
```

The algorithms are checked against an independent brute-force enumerator on 50
seeded random contexts plus edge cases; the trace builder against networkx's
`transitive_reduction`; the API through `fastapi.testclient`; and the frontend
through an integration test that drives the real component tree against the
committed golden traces.

`backend/tests/` is the real suite. `backend/testing/` and `backend/notebooks/`
hold older research scripts that target obsolete APIs; they are kept for their
history, not run.

## Background

See [`PLAN.md`](./PLAN.md) for the design decisions and the progress log, and
[`AGENTS.md`](./AGENTS.md) for the detailed file-by-file map and the invariants
to preserve. [`docs/trace-format.md`](./docs/trace-format.md) specifies the
trace JSON.
