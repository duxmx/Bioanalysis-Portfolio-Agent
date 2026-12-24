"""The ``bpa`` command.

Subcommands register here as (name, help, loader) rather than by importing
their implementation at module load. A loader runs only when its subcommand
is actually invoked, so ``bpa --version`` never pays for the MCP SDK or the
Agent SDK, and a missing optional dependency breaks one subcommand instead of
the whole command (specs/m0-foundation/design.md).

The surface arrives milestone by milestone: ``generate`` in M1,
``standardize`` in M2, ``query`` in M3, ``backtest`` in M4, ``mcp`` in M5,
``assistant`` in M6, ``web`` and ``demo`` in M8.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from portfolio_agent import __version__

if TYPE_CHECKING:
    from portfolio_agent.assistant import Outcome

PROGRAM = "bpa"
DESCRIPTION = "Read-only agent over standardized bioanalytical portfolio data."

# The epilog carries the one thing a reader should know before running
# anything: none of this is real, and nothing can write (ADR-0001, ADR-0008).
EPILOG = """\
All data these commands use is synthetic and every CRO name is fictional. No command writes to
any source system. The query, server and assistant commands read the store
through a read-only connection, and the assistant also keeps a log of questions.
"""

# A subcommand's loader: given the subparser, it attaches that command's
# arguments and returns the function that runs it. Both halves are deferred,
# so nothing a subcommand needs is imported until it is chosen.
Runner = Callable[[argparse.Namespace], int]
Loader = Callable[[argparse.ArgumentParser], Runner]


@dataclass(frozen=True, slots=True)
class Subcommand:
    """One registered subcommand, named and described without importing it.

    ``summary`` is the one-line help argparse shows; ``load`` is called only
    when this command is the one chosen.
    """

    name: str
    summary: str
    load: Loader


def _load_generate(parser: argparse.ArgumentParser) -> Runner:
    """Rewrite the committed fixtures from the seed (M1)."""
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write; fail if the fixtures differ from the seed",
    )

    def run(args: argparse.Namespace) -> int:
        from portfolio_agent.generate import FIXTURES, fixtures_match_seed, write_fixtures

        if args.check:
            differences = fixtures_match_seed()
            if differences:
                for name in differences:
                    print(f"{name}: differs from the seed")
                return 1
            print("fixtures match the seed")
            return 0
        for path in write_fixtures():
            print(f"wrote {path.relative_to(FIXTURES.parent)}")
        return 0

    return run


def _load_standardize(parser: argparse.ArgumentParser) -> Runner:
    """Load both sources into the store (M2)."""
    parser.add_argument("--db", type=Path, default=Path("data/portfolio.db"), help="the store")
    parser.add_argument("--fixtures", type=Path, help="folder holding both source files")
    parser.add_argument("--actor", default="bpa", help="who the audit log says loaded it")

    def run(args: argparse.Namespace) -> int:
        from contextlib import closing

        from portfolio_agent.connectors.mock import MockPortfolioSource, MockSampleTracker
        from portfolio_agent.db import connect
        from portfolio_agent.generate import AS_OF, FIXTURES
        from portfolio_agent.standardize import load

        folder = args.fixtures or FIXTURES
        with closing(connect(args.db)) as conn:
            result = load(
                conn,
                MockPortfolioSource(folder),
                MockSampleTracker(folder),
                as_of=AS_OF.date(),
                actor=args.actor,
            )
        print(
            f"loaded {result.studies} studies, {result.milestones} milestones and "
            f"{result.sample_counts} sample counts into {args.db}"
        )
        print(f"{sum(result.issues.values())} values reported rather than guessed:")
        for problem, count in sorted(result.issues.items()):
            print(f"  {count:>3}  {problem}")
        return 0

    return run


def _load_query(parser: argparse.ArgumentParser) -> Runner:
    """Ask the store one question and print the answer as JSON (M3)."""
    parser.add_argument("name", help="the question, such as overdue_milestones")
    parser.add_argument(
        "arguments", nargs="*", metavar="key=value", help="such as cro=CRO-01 as_of=2026-11-01"
    )
    parser.add_argument("--db", type=Path, default=Path("data/portfolio.db"), help="the store")

    def run(args: argparse.Namespace) -> int:
        import sys
        from contextlib import closing

        from pydantic import ValidationError

        from portfolio_agent.query import QUERIES, QueryError, open_read_only

        if args.name not in QUERIES:
            print(f"unknown question {args.name!r}; one of: {', '.join(QUERIES)}", file=sys.stderr)
            return 2
        malformed = [a for a in args.arguments if "=" not in a]
        if malformed:
            print(f"expected key=value, got {malformed[0]!r}", file=sys.stderr)
            return 2
        arguments = dict(a.split("=", 1) for a in args.arguments)
        try:
            with closing(open_read_only(args.db)) as conn:
                result = QUERIES[args.name](conn, **arguments)
        except QueryError as exc:
            print(exc, file=sys.stderr)
            return 1
        except ValidationError as exc:
            for error in exc.errors():
                print(f"{error['loc'][-1]}: {error['msg']}", file=sys.stderr)
            return 2
        print(result.model_dump_json(indent=2))
        return 0

    return run


def _load_backtest(parser: argparse.ArgumentParser) -> Runner:
    """Score past forecasts against what happened (M4)."""
    parser.add_argument("--db", type=Path, default=Path("data/portfolio.db"), help="the store")
    parser.add_argument(
        "--seeds",
        metavar="FIRST-LAST",
        help="use newly generated portfolios instead of the store, such as 5000-5029",
    )
    parser.add_argument("--studies", type=int, default=40, help="studies in each, with --seeds")
    parser.add_argument(
        "--check", type=Path, metavar="FILE", help="fail unless FILE holds exactly this result"
    )

    def run(args: argparse.Namespace) -> int:
        import re
        import sys
        from contextlib import closing

        from portfolio_agent.forecast.backtest import run_backtest
        from portfolio_agent.forecast.report import many_portfolios, one_portfolio
        from portfolio_agent.forecast.validation import run_seeds
        from portfolio_agent.query import QueryError, open_read_only
        from portfolio_agent.query.queries import data_date

        if args.seeds:
            match = re.fullmatch(r"(\d+)-(\d+)", args.seeds)
            if not match or int(match[1]) > int(match[2]):
                print(f"expected FIRST-LAST, got {args.seeds!r}", file=sys.stderr)
                return 2
            seeds = range(int(match[1]), int(match[2]) + 1)
            try:
                text = many_portfolios(seeds, args.studies, run_seeds(seeds, args.studies))
            except ValueError as exc:
                print(exc, file=sys.stderr)
                return 2
        else:
            try:
                with closing(open_read_only(args.db)) as conn:
                    text = one_portfolio(run_backtest(conn, data_date(conn)))
            except QueryError as exc:
                print(exc, file=sys.stderr)
                return 1
        print(text)
        if args.check and text not in args.check.read_text(encoding="utf-8"):
            print(f"{args.check} does not hold this result", file=sys.stderr)
            return 1
        return 0

    return run


def _load_mcp(parser: argparse.ArgumentParser) -> Runner:
    """Serve the questions to a model's host over stdin and stdout (M5)."""
    parser.add_argument("--db", type=Path, default=Path("data/portfolio.db"), help="the store")

    def run(args: argparse.Namespace) -> int:
        import sys

        from portfolio_agent.mcp.server import build_server
        from portfolio_agent.query import QueryError

        try:
            server = build_server(args.db)
        except QueryError as exc:
            print(exc, file=sys.stderr)
            return 1
        # From here stdout carries the protocol. The SDK logs to stderr.
        server.run("stdio")
        return 0

    return run


def _load_assistant(parser: argparse.ArgumentParser) -> Runner:
    """Ask a model, which answers from the tools (M6, ADR-0011)."""
    from portfolio_agent import assistant

    parser.add_argument("question", nargs="?", help="leave it out to ask several in turn")
    parser.add_argument("--brief", action="store_true", help="ask for a weekly oversight brief")
    parser.add_argument("--db", type=Path, default=Path("data/portfolio.db"), help="the store")
    parser.add_argument("--model", default=assistant.DEFAULT_MODEL, help="default: %(default)s")
    parser.add_argument(
        "--max-turns",
        type=int,
        default=assistant.DEFAULT_MAX_TURNS,
        help="model responses per question (default: %(default)s)",
    )
    parser.add_argument(
        "--max-cost",
        type=float,
        default=assistant.DEFAULT_MAX_COST_USD,
        help="US dollars per question, by the SDK's estimate (default: %(default)s)",
    )

    def run(args: argparse.Namespace) -> int:
        """Exit 0 for complete answers, 1 when one was not, 2 when something
        needed is missing. Nothing is started in the last case."""
        import sqlite3
        import sys
        import tempfile
        from contextlib import closing

        from portfolio_agent.db.query_log import open_query_log
        from portfolio_agent.query import QueryError, open_read_only
        from portfolio_agent.query.queries import data_date

        def refuse(why: object) -> int:
            print(why, file=sys.stderr)
            return 2

        if args.brief and args.question:
            return refuse("give a question or --brief, not both")
        # Written so that nan is refused too: it would never be exceeded.
        if args.max_turns < 1 or not 0 < args.max_cost < float("inf"):
            return refuse("--max-turns and --max-cost must be above zero, and finite")
        if not assistant.api_key_is_set():
            return refuse("set ANTHROPIC_API_KEY: this command runs a model, which is billed")
        try:
            sdk = assistant.load_sdk()
        except ImportError:
            return refuse(assistant.INSTALL_HINT)
        try:
            with closing(open_read_only(args.db)) as conn:
                data_date(conn)
            log = open_query_log(args.db)
        except QueryError as exc:
            return refuse(exc)
        except sqlite3.Error as exc:
            return refuse(f"the query log cannot be written, so nothing was asked: {exc}")

        # A model can write characters that this terminal cannot show.
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="replace")
        once = assistant.WEEKLY_BRIEF if args.brief else args.question
        outcome, complete = None, True
        with (
            closing(log),
            tempfile.TemporaryDirectory(prefix="session-", ignore_cleanup_errors=True) as workspace,
        ):
            options = assistant.build_options(
                args.db,
                Path(workspace),
                model=args.model,
                max_turns=args.max_turns,
                max_cost=args.max_cost,
            )
            while question := once or _next_question():
                outcome = assistant.ask(question, options, sdk=sdk, log=log, after=outcome)
                _print_outcome(outcome, args.model)
                complete = complete and outcome.ok
                if once:
                    break
        return 0 if complete else 1

    return run


def _next_question() -> str:
    """The next question typed, or nothing at an empty line or the end."""
    try:
        return input("\nQuestion (empty to stop): ").strip()
    except EOFError:
        return ""


def _print_outcome(outcome: Outcome, model: str) -> None:
    import sys

    if outcome.answer:
        print(outcome.answer)
    statuses = [call.status.value for call in outcome.tool_calls]
    calls = ", ".join(f"{statuses.count(s)} {s}" for s in dict.fromkeys(statuses)) or "none"
    cost = "unknown" if outcome.cost_usd is None else f"about {outcome.cost_usd:.4f} USD"
    print(f"\n[{model}; responses: {outcome.turns}; tool calls: {calls}; cost: {cost}]")
    if outcome.stray_tools or outcome.missing_tools:
        wrong = ", ".join((*outcome.stray_tools, *outcome.missing_tools))
        print(
            f"stopped: the session did not have exactly the eight tools: {wrong}", file=sys.stderr
        )
    elif not outcome.ok:
        print(f"this is not a complete answer: {outcome.ended}", file=sys.stderr)


def _load_web(parser: argparse.ArgumentParser) -> Runner:
    """Serve the pages on this computer only (M8, ADR-0012)."""
    from portfolio_agent import assistant

    parser.add_argument("--db", type=Path, default=Path("data/portfolio.db"), help="the store")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--model", default=assistant.DEFAULT_MODEL, help="the model that answers")
    parser.add_argument(
        "--max-cost",
        type=float,
        default=assistant.DEFAULT_MAX_COST_USD,
        help="US dollars for one question",
    )
    parser.add_argument(
        "--max-total", type=float, default=1.0, help="US dollars until the server is restarted"
    )

    def run(args: argparse.Namespace) -> int:
        import sys

        import uvicorn

        from portfolio_agent.query import QueryError
        from portfolio_agent.web.app import HOST, create_app
        from portfolio_agent.web.chat import Chat

        # Written so that nan is refused too: it would never be exceeded.
        if not all(0 < limit < float("inf") for limit in (args.max_cost, args.max_total)):
            print("--max-cost and --max-total must be above zero, and finite", file=sys.stderr)
            return 2
        chat = Chat(args.db, model=args.model, max_cost=args.max_cost, max_total=args.max_total)
        try:
            app = create_app(args.db, chat, port=args.port)
        except QueryError as exc:
            chat.close()
            print(exc, file=sys.stderr)
            return 1
        # Said here and not on the pages, which are written for a visitor.
        needs = {
            "no_key": "the assistant is off: set ANTHROPIC_API_KEY and start again to use it",
            "no_sdk": "the assistant is off: pip install -r requirements-assistant.txt",
            None: f"each question is billed to your API key, at most about {args.max_cost:.2f} USD,"
            f" and {args.max_total:.2f} USD until a restart",
        }
        print(needs[chat.missing()])
        print(f"open http://{HOST}:{args.port} (Ctrl+C stops it)")
        uvicorn.run(app, host=HOST, port=args.port, log_level="warning")
        return 0

    return run


def _load_demo(parser: argparse.ArgumentParser) -> Runner:
    """Write the demo's files (M8). Run from a clone, which has the recorded answers."""
    parser.add_argument("folder", type=Path, help="an empty folder, or an earlier demo")

    def run(args: argparse.Namespace) -> int:
        import sys

        from portfolio_agent.web.demo import NoDemoError, write

        try:
            written = write(args.folder)
        except NoDemoError as exc:
            print(exc, file=sys.stderr)
            return 1
        print(f"wrote {len(written)} pages into {args.folder}")
        return 0

    return run


# Order here is the order in --help.
SUBCOMMANDS: tuple[Subcommand, ...] = (
    Subcommand(
        "generate",
        "rewrite the synthetic fixtures from the project's seed",
        _load_generate,
    ),
    Subcommand(
        "standardize",
        "load both sources into the store and report what could not be mapped",
        _load_standardize,
    ),
    Subcommand(
        "query",
        "ask the store one question, read-only, and print the answer as JSON",
        _load_query,
    ),
    Subcommand(
        "backtest",
        "score past forecasts against what happened, beside the plan",
        _load_backtest,
    ),
    Subcommand(
        "mcp",
        "serve the questions as read-only tools to a model's host, over stdio",
        _load_mcp,
    ),
    Subcommand(
        "assistant",
        "ask a model, which answers from the tools; needs an API key and is billed",
        _load_assistant,
    ),
    Subcommand(
        "web",
        "open the portfolio and the assistant in a browser, on this computer only",
        _load_web,
    ),
    Subcommand(
        "demo",
        "write the pages and the recorded answers as files, with no key and no model",
        _load_demo,
    ),
)


def build_parser() -> argparse.ArgumentParser:
    """The argument parser, with every registered subcommand attached."""
    parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"{PROGRAM} {__version__}")
    # required=False so that `bpa` with no arguments reaches our own usage
    # message and exit code rather than argparse's, which differ (M0-REQ-01c).
    commands = parser.add_subparsers(dest="command", metavar="<command>")
    for subcommand in SUBCOMMANDS:
        # add_help=False so that `bpa <command> --help` falls through to the
        # real parser built in main(). This placeholder knows only the name,
        # so its help would list no flags and be actively misleading.
        commands.add_parser(subcommand.name, help=subcommand.summary, add_help=False)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command. Returns the process exit code.

    Returns rather than raises SystemExit, so the suite can call it directly
    and read the code (tests/test_cli.py).
    """
    parser = build_parser()
    # First pass only finds the command. A subcommand's own flags are
    # unknown here, because build_parser attaches each command's name and
    # summary without importing it; the second pass below validates them.
    args, rest = parser.parse_known_args(argv)

    if args.command is None:
        # No subcommand: usage on stderr and a non-zero code, because a bare
        # `bpa` asked for nothing and got nothing (M0-REQ-01c).
        parser.print_usage()
        if not SUBCOMMANDS:
            print(
                f"{PROGRAM}: no commands yet. The data, query, server and assistant"
                " commands arrive in later milestones; see README.md.",
            )
        return 2

    chosen = next(s for s in SUBCOMMANDS if s.name == args.command)
    # Second pass: the command's loader attaches its arguments, then they are
    # parsed. Importing the implementation happens here and nowhere earlier.
    full = argparse.ArgumentParser(prog=f"{PROGRAM} {chosen.name}", description=chosen.summary)
    run = chosen.load(full)
    return run(full.parse_args(rest))
