"""The FastAPI application (PLAN.md C1).

    uvicorn api.main:app --app-dir backend --reload --port 8000

Everything lives under `/api`. In development the Vite dev server proxies to it,
so there is no cross-origin traffic; the permissive localhost CORS below is only
a convenience for running the frontend on its own. In production the built
frontend is served from the same app (see `FCA_FRONTEND_DIST`).
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from api.routes import algorithms, datasets, trace
from api.schemas import Limits
from api.services.contexts import NotFound
from tracing import context_tools
from tracing.context_tools import ContextError
from tracing.registry import UnknownAlgorithm

ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = Path(os.environ.get("FCA_FRONTEND_DIST", ROOT / "frontend" / "dist"))

app = FastAPI(
    title="FCA Lattice Visualiser",
    version="1.0.0",
    summary="Step-by-step construction of concept lattices.",
    description=(
        "Pick a formal context and a concept-enumeration algorithm and get back "
        "the whole construction as a list of steps: each one carries the graph "
        "operations that change the diagram and a sentence explaining what the "
        "algorithm just decided."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------ error handling
#
# The domain raises plain exceptions; the HTTP meaning is attached here, once.


@app.exception_handler(ContextError)
def _invalid_context(_: Request, error: ContextError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.exception_handler(NotFound)
def _not_found(_: Request, error: NotFound) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(UnknownAlgorithm)
def _unknown_algorithm(_: Request, error: UnknownAlgorithm) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(error.args[0])})


# -------------------------------------------------------------------- routes


@app.get("/api/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/limits", response_model=Limits, tags=["meta"])
def limits() -> Limits:
    """The bounds the UI should enforce, so they live in one place."""
    return Limits(
        max_objects=context_tools.MAX_OBJECTS,
        max_attributes=context_tools.MAX_ATTRIBUTES,
        max_upload_bytes=context_tools.MAX_UPLOAD_BYTES,
        default_max_concepts=context_tools.DEFAULT_MAX_CONCEPTS,
        hard_max_concepts=context_tools.HARD_MAX_CONCEPTS,
        default_max_steps=context_tools.DEFAULT_MAX_STEPS,
        hard_max_steps=context_tools.HARD_MAX_STEPS,
    )


app.include_router(datasets.router, prefix="/api")
app.include_router(algorithms.router, prefix="/api")
app.include_router(trace.router, prefix="/api")


# ------------------------------------------------------------ built frontend


def mount_frontend(app: FastAPI, dist: Path = FRONTEND_DIST) -> bool:
    """Serve the built frontend at `/`, with SPA fallback, when it exists."""
    if not (dist / "index.html").is_file():
        return False

    root = dist.resolve()
    app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        # An unknown API route must stay an API error. Without this the
        # catch-all would answer /api/typo with the app's index.html and a 200,
        # so a misspelled endpoint would look like a success to the caller and
        # fail later, confusingly, at JSON parsing.
        if path == "api" or path.startswith("api/"):
            raise NotFound(f"No such endpoint: /{path}")

        # `path` is the unquoted URL path, so it can still contain `..` even
        # though both Starlette and well-behaved clients normalise it away.
        # Resolve and confirm the result is inside dist before serving it.
        candidate = (root / path).resolve()
        inside = candidate == root or root in candidate.parents
        if path and inside and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(root / "index.html")

    return True


mount_frontend(app)
