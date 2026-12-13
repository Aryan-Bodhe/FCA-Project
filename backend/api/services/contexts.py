"""Resolving, caching and shrinking the contexts the API serves (PLAN.md C1).

Two sources, one pipeline:

* `data/*.csv` -- read once and cached by file modification time.
* uploads      -- validated, then held **in memory only**, keyed by the SHA-256
  of the file. Nothing is written to disk, so there is no upload directory to
  clean up, no filename to sanitise and no path to traverse. The trade is that
  an upload disappears when the server restarts, which the API reports as a 404
  telling the user to upload again.

Everything a route needs goes through `resolve()`, so validation, sub-context
restriction and minimum support are applied in exactly one place.
"""

from __future__ import annotations

import hashlib
import os
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd

from models import FormalContext
from tracing.context_tools import (
    MAX_UPLOAD_BYTES,
    ContextError,
    parse_csv,
    restrict,
    validate_frame,
)

# backend/api/services/contexts.py -> [0]=services [1]=api [2]=backend [3]=root
ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.environ.get("FCA_DATA_DIR", ROOT / "data"))

#: How many uploaded contexts to keep. Small on purpose: this is a teaching tool
#: on someone's laptop, not a storage service.
UPLOAD_CACHE_SIZE = 16


class NotFound(LookupError):
    """No such dataset or upload. The API maps this to HTTP 404."""


@dataclass(frozen=True)
class LoadedContext:
    """A validated context plus where it came from."""

    id: str
    kind: str
    name: str
    frame: pd.DataFrame

    @property
    def context(self) -> FormalContext:
        return FormalContext.from_pandas(self.frame)

    @property
    def objects(self) -> list[str]:
        return [str(label) for label in self.frame.index]

    @property
    def attributes(self) -> list[str]:
        return [str(label) for label in self.frame.columns]

    @property
    def matrix(self) -> list[list[int]]:
        return self.frame.to_numpy().astype(int).tolist()


# ------------------------------------------------------------------- datasets


def pretty_name(stem: str) -> str:
    """`fca_benchmark_20x12` -> `Benchmark 20x12`."""
    cleaned = stem.removeprefix("fca_").replace("_", " ").strip()
    return cleaned[:1].upper() + cleaned[1:] if cleaned else stem


def dataset_ids() -> list[str]:
    if not DATA_DIR.is_dir():
        return []
    return sorted(path.stem for path in DATA_DIR.glob("*.csv"))


@lru_cache(maxsize=32)
def _read_dataset(dataset_id: str, _mtime: float) -> pd.DataFrame:
    """Cached by modification time, so editing a CSV picks it up on reload."""
    return validate_frame(pd.read_csv(DATA_DIR / f"{dataset_id}.csv", index_col=0))


def load_dataset(dataset_id: str) -> LoadedContext:
    path = DATA_DIR / f"{dataset_id}.csv"
    # Keep the id a plain file stem: never let it walk out of the data dir.
    if "/" in dataset_id or "\\" in dataset_id or ".." in dataset_id or not path.is_file():
        raise NotFound(
            f"Unknown dataset {dataset_id!r}. Available: {', '.join(dataset_ids())}"
        )
    frame = _read_dataset(dataset_id, path.stat().st_mtime)
    return LoadedContext(
        id=dataset_id, kind="dataset", name=pretty_name(dataset_id), frame=frame
    )


# -------------------------------------------------------------------- uploads

_uploads: OrderedDict[str, LoadedContext] = OrderedDict()


def store_upload(text: str, name: str | None = None) -> LoadedContext:
    """Validate uploaded CSV text and keep it in memory, keyed by content hash."""
    if len(text.encode("utf-8")) > MAX_UPLOAD_BYTES:
        raise ContextError(f"File is larger than {MAX_UPLOAD_BYTES // 1000} kB.")

    frame = parse_csv(text)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    loaded = LoadedContext(
        id=digest, kind="upload", name=name or f"Upload {digest[:6]}", frame=frame
    )
    _uploads[digest] = loaded
    _uploads.move_to_end(digest)
    while len(_uploads) > UPLOAD_CACHE_SIZE:
        _uploads.popitem(last=False)

    return loaded


def load_upload(upload_id: str) -> LoadedContext:
    loaded = _uploads.get(upload_id)
    if loaded is None:
        raise NotFound(
            "That upload is no longer available (uploads are kept in memory and "
            "are lost when the server restarts). Please upload the file again."
        )
    _uploads.move_to_end(upload_id)
    return loaded


def clear_uploads() -> None:
    """Used by tests."""
    _uploads.clear()


# ------------------------------------------------------------------- resolving


def load(kind: str, context_id: str) -> LoadedContext:
    if kind == "upload":
        return load_upload(context_id)
    return load_dataset(context_id)


def resolve(
    kind: str,
    context_id: str,
    objects: list[str] | None = None,
    attributes: list[str] | None = None,
) -> tuple[LoadedContext, FormalContext, bool]:
    """Load a context and apply a sub-context selection.

    Returns `(source, context, restricted)` where `restricted` says whether the
    selection actually removed anything -- the trace mentions it in the first
    step so a student is never confused about which table they are looking at.
    """
    source = load(kind, context_id)
    frame = source.frame

    if objects is not None or attributes is not None:
        frame = restrict(frame, objects, attributes)

    restricted = frame.shape != source.frame.shape
    return source, FormalContext.from_pandas(frame), restricted
