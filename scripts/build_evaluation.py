"""Rewrite the evaluation questions and their answers from code (M7-REQ-01c).

    python scripts/build_evaluation.py

Only to be run before the test set has been used. ``tests/test_evaluation.py`` fails if
the committed files are not what this writes.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from portfolio_agent.evaluation.questions import (
    FOLDER,
    SETS,
    as_text,
    build_store,
    items,
)

for name in SETS:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        found = items(name, build_store(name, Path(folder)))
    (FOLDER / f"{name}.json").write_text(as_text(found), encoding="utf-8", newline="\n")
    print(f"{name}: {len(found)} questions")
