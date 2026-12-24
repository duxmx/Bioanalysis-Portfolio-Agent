"""Test both forecast gaps on the second set of public trials (M11, ADR-0015).

    python scripts/backtest_fresh_trials.py
    python scripts/backtest_fresh_trials.py --check docs/forecasting.md
    python scripts/backtest_fresh_trials.py --development

Reads a committed extract, so it needs no key and no network. ``--development`` uses the
first extract, on which the methods were chosen, so its scores are not a result. The rules
are in ``specs/m11-fresh-trials/design.md``.
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from portfolio_agent.forecast import fresh_trials, report, trials

EVALUATION = Path(__file__).resolve().parent.parent / "evaluation"
SEEDS = range(5000, 5030)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", type=Path, metavar="FILE", help="fail unless FILE holds this")
    parser.add_argument("--development", action="store_true", help="use the first extract")
    options = parser.parse_args()
    folder = "trials" if options.development else "trials-other-sponsors"
    found = trials.read(EVALUATION / folder / "trials.csv")
    with ProcessPoolExecutor(4) as pool:
        result = fresh_trials.run(found, pool.map)
        parts = [report.fresh_trials(result), report.against_never(result)]
        if not options.development:
            pairs = [p for p in pool.map(fresh_trials.portfolio_rankings, SEEDS) if p]
            parts.append(report.against_days_left(pairs))
    print("\n\n".join(parts))
    if options.check:
        held = options.check.read_text(encoding="utf-8")
        if any(block not in held for part in parts for block in part.split("\n\n")):
            print(f"\n{options.check} does not hold this result.", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
