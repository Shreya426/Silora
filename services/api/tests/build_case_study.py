"""Regenerate the server assistant reference and browser test fixture."""

import json
from pathlib import Path

from app.services.sahya import build

if __name__ == "__main__":
    out = Path(__file__).resolve().parents[3] / "apps/web/src/features/study/book.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf8")
