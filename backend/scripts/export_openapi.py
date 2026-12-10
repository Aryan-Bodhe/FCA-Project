"""Write `docs/openapi.json`, the source for the frontend's TypeScript types.

    PYTHONPATH=backend python3 backend/scripts/export_openapi.py

The file is committed and `backend/tests/test_api.py` checks it is current, so
the frontend types can never silently drift from the API.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

OUTPUT = ROOT / "docs" / "openapi.json"


def document() -> str:
    from api.main import app

    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    text = document()
    changed = not OUTPUT.exists() or OUTPUT.read_text() != text
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text)
    print(f"{'updated' if changed else '  same '}  {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
