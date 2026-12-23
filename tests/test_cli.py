"""The ``bpa`` command's behavior and exit codes."""

from __future__ import annotations

import json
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


def test_generate_check_passes_on_the_committed_fixtures(capsys):
    """`bpa generate --check` agrees with what is committed.

    Covers: M1-REQ-03c
    """
    assert main(["generate", "--check"]) == 0
    assert "match the seed" in capsys.readouterr().out


def test_generate_writes_both_fixtures(tmp_path, monkeypatch, capsys):
    """`bpa generate` rewrites the fixtures and says what it wrote.

    Covers: M1-REQ-03c
    """
    from portfolio_agent import generate as generator

    monkeypatch.setattr(generator, "FIXTURES", tmp_path)
    assert main(["generate"]) == 0
    written = capsys.readouterr().out
    assert "workfront.json" in written
    assert "samples.json" in written
    assert (tmp_path / "workfront.json").is_file()
    assert (tmp_path / "samples.json").is_file()


def test_generate_check_fails_when_a_fixture_differs(tmp_path, monkeypatch, capsys):
    """A fixture that no longer matches the seed is reported, not accepted.

    Covers: M1-REQ-03c, ADR-0008
    """
    from portfolio_agent import generate as generator

    monkeypatch.setattr(generator, "FIXTURES", tmp_path)
    (tmp_path / "workfront.json").write_text('{"data": {}}', encoding="utf-8")
    (tmp_path / "samples.json").write_text('{"records": []}', encoding="utf-8")
    assert main(["generate", "--check"]) == 1
    output = capsys.readouterr().out
    assert "workfront.json: differs from the seed" in output


def test_a_subcommand_is_not_imported_until_it_is_chosen():
    """The registry names each command without importing its implementation.

    Keeps `bpa --version` from paying for the MCP and Agent SDKs once those
    arrive in M5 and M6.

    Covers: M0-REQ-01d
    """
    from portfolio_agent.cli import SUBCOMMANDS

    for subcommand in SUBCOMMANDS:
        assert callable(subcommand.load)
        assert subcommand.summary.strip()
    assert "generate" in {s.name for s in SUBCOMMANDS}


def test_standardize_loads_the_store_and_says_what_it_could_not_map(tmp_path, capsys):
    """Covers: M2-REQ-07a"""
    store = tmp_path / "new" / "portfolio.db"
    assert main(["standardize", "--db", str(store)]) == 0
    output = capsys.readouterr().out
    assert "loaded 40 studies, 194 milestones and 37 sample counts" in output
    assert "13 values reported rather than guessed" in output
    assert "1  unmapped_value" in output
    assert store.is_file()


@pytest.fixture
def store_path(loaded, tmp_path):
    return str(tmp_path / "portfolio.db")


def test_query_prints_an_answer_as_json(store_path, capsys):
    """Covers: M3-REQ-07a"""
    arguments = ["overdue_milestones", "cro=NorthBay Bio", "as_of=2026-11-01"]
    assert main(["query", *arguments, "--db", store_path]) == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["as_of"] == "2026-11-01"
    assert {x["cro_id"] for x in answer["milestones"]} == {"CRO-01"}


@pytest.mark.parametrize(
    ("arguments", "code", "message"),
    [
        (["everything"], 2, "portfolio_summary"),
        (["get_study", "ST-001"], 2, "key=value"),
        (["get_study"], 2, "study_id"),
        (["portfolio_summary", "group_by=color"], 2, "group_by"),
        (["overdue_milestones", "as_of=soon"], 2, "as_of"),
        (["list_studies", "cro=Nobody"], 1, "Northbay Bioanalytics"),
    ],
)
def test_query_says_what_to_ask_instead(store_path, capsys, arguments, code, message):
    """Covers: M3-REQ-07a"""
    assert main(["query", *arguments, "--db", store_path]) == code
    captured = capsys.readouterr()
    assert message in captured.err
    assert captured.out == ""


def test_query_does_not_create_a_missing_store(tmp_path, capsys):
    """Covers: M3-REQ-01b, M3-REQ-07a"""
    path = tmp_path / "none.db"
    assert main(["query", "list_studies", "--db", str(path)]) == 1
    assert "bpa standardize" in capsys.readouterr().err
    assert not path.exists()
