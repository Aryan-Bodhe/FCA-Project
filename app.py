"""Deployment entrypoint: the FastAPI app, with `backend/` on `sys.path`.

A Python framework project on Vercel is built into a single function from one
entrypoint module, declared as `tool.vercel.entrypoint` in `pyproject.toml`.
The backend is not an installed package -- it is run with `backend/` on
`sys.path` (see AGENTS.md) -- so this module puts it there and re-exports the
application unchanged.

Nothing else is configured here: `api.main` already serves `/api/*` and, when
`frontend/dist` exists, the built frontend at `/` with an SPA fallback. The
Vercel build command creates that directory, and `vercel.json` bundles it, so
one function answers every request.

It is also a working local entrypoint:

    uvicorn app:app --port 8000      # from the repository root
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from api.main import app  # noqa: E402  (the path above has to be set first)

__all__ = ["app"]
