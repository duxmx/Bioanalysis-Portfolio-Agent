"""Ask a live model the evaluation questions. **Billed.**

    python scripts/evaluate_assistant.py development --model claude-haiku-5-5
    python scripts/evaluate_assistant.py development --model claude-haiku-5-5 --go

Without ``--go`` it says what it would ask and the most that could cost, and asks
nothing. Needs ``requirements-assistant.txt`` and ``ANTHROPIC_API_KEY``. The rules are in
``evaluation/README.md``: the test set (``questions``) is asked once on each of two models.

``--report`` scores a run that is already saved and costs nothing. ``--read`` prints the
answers that a person has to read.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from portfolio_agent import assistant
from portfolio_agent.evaluation import run as r
from portfolio_agent.evaluation.questions import SETS


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("set", choices=list(SETS))
    parser.add_argument("--model", required=True)
    parser.add_argument("--run", type=int, default=1, help="number of the development run")
    parser.add_argument("--limit", type=int, help="ask at most this many questions now")
    parser.add_argument("--max-total", type=float, default=1.0, help="US dollars for the run")
    parser.add_argument("--go", action="store_true", help="ask, and be billed")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--read", action="store_true")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")

    path = r.path_of(args.set, args.model, args.run)
    if args.report or args.read:
        attempts = r.load(path)
        print((r.to_read if args.read else r.report)(args.set, attempts))
        return 0
    try:
        setup = r.setup_of(args.set, assistant.DEFAULT_MAX_TURNS, assistant.DEFAULT_MAX_COST_USD)
        left = r.left_to_ask(args.set, path, args.model, setup)[: args.limit]
        most = min(len(left) * assistant.DEFAULT_MAX_COST_USD, args.max_total)
        print(
            f"{len(left)} questions to {args.model}, setup {setup}, into {path.name}."
            f" At most about {most:.2f} USD, plus one response."
        )
        if not args.go:
            print("nothing was asked; add --go to ask and be billed")
            return 0
        if not assistant.api_key_is_set():
            print("set ANTHROPIC_API_KEY: this asks a model, which is billed", file=sys.stderr)
            return 2
        attempts = r.run(
            args.set,
            args.model,
            path,
            sdk=assistant.load_sdk(),
            max_total=args.max_total,
            limit=args.limit,
        )
    except r.RunRefusedError as exc:
        print(exc, file=sys.stderr)
        return 2
    print("\n" + r.report(args.set, attempts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
