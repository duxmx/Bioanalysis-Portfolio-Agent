"""Test the forecaster on public trial records (M10, ADR-0014).

    python scripts/backtest_trials.py
    python scripts/backtest_trials.py --check docs/forecasting.md

Reads the committed extract, so it needs no key and no network. Takes a few minutes.
The rules are in ``specs/m10-real-records/design.md``. This is the only code that reads the
extract.
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from portfolio_agent.forecast import report, trials

REPOSITORY = Path(__file__).resolve().parent.parent

EXTRACT = REPOSITORY / "evaluation" / "trials" / "trials.csv"


def result(terminated_as_finished: bool) -> trials.Result:
    return trials.run(trials.read(EXTRACT), terminated_as_finished=terminated_as_finished)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", type=Path, metavar="FILE", help="fail unless FILE holds exactly this result"
    )
    options = parser.parse_args()
    with ProcessPoolExecutor(2) as pool:
        text = report.trials(*pool.map(result, (False, True)))
    print(text)
    if options.check and text not in options.check.read_text(encoding="utf-8"):
        print(f"\n{options.check} does not hold this result.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
