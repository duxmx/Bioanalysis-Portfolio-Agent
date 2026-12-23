"""The ``bpa`` command's behaviour and exit codes."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

import portfolio_agent
from portfolio_agent import __version__
from portfolio_agent.cli import PROGRAM, build_parser, main


def test_help_exits_zero(capsys):
    """--help prints usage and succeeds.

    Covers: M0-REQ-01c
    """
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
    assert "usage" in capsys.readouterr().out.lower()


def test_no_arguments_prints_usage_and_fails(capsys):
    """A bare `bpa` asked for nothing: usage, and a non-zero code.

    Covers: M0-REQ-01c
    """
    assert main([]) == 2
    assert "usage" in capsys.readouterr().out.lower()


def test_unknown_subcommand_names_it_without_a_traceback(capsys):
    """An unknown command exits non-zero with a message, not a traceback.

    argparse handles this by exiting; the point of the test is that it does,
    and that the unknown name appears in what the user sees.

    Covers: M0-REQ-01d
    """
    with pytest.raises(SystemExit) as exit_info:
        main(["scorecard"])
    assert exit_info.value.code != 0
    assert "scorecard" in capsys.readouterr().err


def test_version_flag_reports_the_package_version(capsys):
    """--version prints the one version the package defines.

    Covers: M0-REQ-01b
    """
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"{PROGRAM} {__version__}"


def test_command_and_module_report_the_same_version():
    """`python -m portfolio_agent --version` matches the imported version.

    Run as a subprocess because the module entry point is the thing under
    test: it is a separate path to `main` and could drift from it.

    The child is given the directory this package was imported from, so the
    suite passes with only requirements-dev.txt installed and no editable
    install of the project itself (M0-REQ-02a).

    Covers: M0-REQ-01b
    """
    import_root = Path(portfolio_agent.__file__).resolve().parent.parent
    environment = {**os.environ, "PYTHONPATH": str(import_root)}
    result = subprocess.run(
        [sys.executable, "-m", "portfolio_agent", "--version"],
        capture_output=True,
        text=True,
        check=True,
        env=environment,
    )
    assert result.stdout.strip() == f"{PROGRAM} {__version__}"


def test_the_epilog_says_nothing_can_write():
    """`bpa --help` tells the reader the data is synthetic and nothing writes.

    Covers: ADR-0001, ADR-0008
    """
    epilog = build_parser().epilog or ""
    assert "synthetic" in epilog
    assert "read-only" in epilog


def test_no_subcommand_is_registered_twice():
    """Two milestones cannot register the same command name.

    Vacuous in M0 and deliberately so: it fails on the commit that would
    introduce the clash, rather than being written after one appears.

    Covers: M0-REQ-01d
    """
    from portfolio_agent.cli import SUBCOMMANDS

    names = [s.name for s in SUBCOMMANDS]
    assert len(names) == len(set(names)), names
