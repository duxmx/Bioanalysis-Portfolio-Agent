"""The ``bpa`` command.

Subcommands register here as (name, help, loader) rather than by importing
their implementation at module load. A loader runs only when its subcommand
is actually invoked, so ``bpa --version`` never pays for the MCP SDK or the
Agent SDK, and a missing optional dependency breaks one subcommand instead of
the whole command (specs/m0-foundation/design.md).

M0 registers none: the surface arrives milestone by milestone
(``standardize`` in M2, ``query`` in M3, ``forecast`` in M4, ``mcp`` in M5,
``assistant`` in M6, ``evaluate`` in M7).
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from portfolio_agent import __version__

PROGRAM = "bpa"
DESCRIPTION = "Read-only agent over standardized bioanalytical portfolio data."

# The epilog carries the one thing a reader should know before running
# anything: none of this is real, and nothing can write (ADR-0001, ADR-0008).
EPILOG = """\
All data is synthetic and every CRO name is fictional. No command writes to
any source system, and the query, server and assistant commands hold a
read-only database connection.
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


# Populated by later milestones. Order here is the order in --help.
SUBCOMMANDS: tuple[Subcommand, ...] = ()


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
        commands.add_parser(subcommand.name, help=subcommand.summary)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command. Returns the process exit code.

    Returns rather than raises SystemExit, so the suite can call it directly
    and read the code (tests/test_cli.py).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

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
    # Re-parse under the chosen subcommand, now that its arguments are known.
    parser = build_parser()
    run = chosen.load(parser)
    return run(args)
