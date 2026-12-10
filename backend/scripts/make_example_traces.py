"""Regenerate the committed example traces in `docs/examples/`.

Run from the repository root:

    PYTHONPATH=backend python3 backend/scripts/make_example_traces.py

The files are golden fixtures: `backend/tests/test_generator.py` regenerates them
and compares, so a change in trace output has to be reviewed as a diff rather
than slipping through. They also serve as the frontend's offline fixtures.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import pandas as pd  # noqa: E402

from models import FormalContext  # noqa: E402
from tracing.context_tools import validate_frame  # noqa: E402
from tracing.generator import generate_trace  # noqa: E402
from tracing.schema import Trace  # noqa: E402

DATA_DIR = Path(os.environ.get("FCA_DATA_DIR", ROOT / "data"))
EXAMPLES_DIR = ROOT / "docs" / "examples"

#: (output name, dataset, algorithm, granularity)
EXAMPLES = [
    ("airlines_next_closure_concept", "fca_airlines", "next_closure", "concept"),
    ("airlines_close_by_one_concept", "fca_airlines", "close_by_one", "concept"),
    ("airlines_in_close_concept", "fca_airlines", "in_close", "concept"),
    ("airlines_next_closure_detailed", "fca_airlines", "next_closure", "detailed"),
    ("airlines_in_close_detailed", "fca_airlines", "in_close", "detailed"),
]


def build(dataset: str, algorithm: str, granularity: str) -> Trace:
    frame = validate_frame(pd.read_csv(DATA_DIR / f"{dataset}.csv", index_col=0))
    return generate_trace(
        FormalContext.from_pandas(frame),
        dataset=dataset,
        algorithm=algorithm,
        granularity=granularity,
    )


def serialise(trace: Trace) -> str:
    payload = trace.model_dump(by_alias=True, mode="json", exclude_none=True)
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    EXAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    for name, dataset, algorithm, granularity in EXAMPLES:
        path = EXAMPLES_DIR / f"{name}.json"
        text = serialise(build(dataset, algorithm, granularity))
        changed = not path.exists() or path.read_text() != text
        path.write_text(text)
        size = len(text) / 1024
        print(f"{'updated' if changed else '  same '}  {path.relative_to(ROOT)}  ({size:.1f} kB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
