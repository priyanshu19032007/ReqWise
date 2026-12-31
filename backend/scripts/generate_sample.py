from __future__ import annotations

import json
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.services.verifier import analyze_brief  # noqa: E402

SAMPLE_INPUT = "Build a modern website quickly."
OUTPUT_PATH = _BACKEND_DIR / "sample_response.json"


def main() -> None:
    """Run the real analyze_brief pipeline on the canonical sample and write JSON."""
    response = analyze_brief(SAMPLE_INPUT, "website")
    OUTPUT_PATH.write_text(
        json.dumps(response.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote sample response to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
