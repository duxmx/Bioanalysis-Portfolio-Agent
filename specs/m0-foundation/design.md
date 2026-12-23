# M0: Foundation - Design

- **Status:** Agreed
- **Implements:** M0-REQ-01 to M0-REQ-06

## Approach

A `src/` layout package, installed editable, with tool configuration and
dependency ranges in `pyproject.toml` and `requirements*.txt`, a CLI built on
`argparse`, and a two-job CI workflow. The decisions below are the ones worth
arguing about; the rest is convention.

```
src/portfolio_agent/
  __init__.py        __version__, the one place it is defined
  __main__.py        python -m portfolio_agent
  cli.py             argparse parser, subcommand registry, main()
tests/
  test_package.py    version, imports, layout
  test_cli.py        the command's behaviour and exit codes
  test_project.py    the repository's own invariants (CI, ADR citations)
```

### Where the version lives

`__init__.py` defines `__version__`, and `pyproject.toml` reads it with
setuptools' dynamic metadata. One definition, so the installed distribution
and the imported module cannot disagree. A test asserts the CLI, the module
entry point and the package all report the same string (M0-REQ-01b).

### The CLI shape

`argparse` with subparsers, not Click or Typer. The command surface is small
and fixed by the brief: `standardize`, `query`, `forecast`, `mcp`, `assistant`
and `evaluate` arrive in their own milestones. argparse is in the standard
library, so it adds no dependency to a project whose dependency list is itself
part of what a reviewer reads.

Subcommands register into a dictionary in `cli.py` rather than each importing
its implementation at module load. A later milestone's heavy import (the MCP
SDK, the Agent SDK, the Anthropic client) then costs nothing until its
subcommand is actually run, which keeps `bpa --version` fast and keeps a
missing optional dependency from breaking the whole command.

In M0 the registry is empty and `bpa` prints usage. The registry mechanism is
built now, with tests, because adding it later means revisiting every
subcommand added in between.

### Tests about the repository itself

`test_project.py` makes three properties of the repository testable rather
than conventional:

1. The CI workflow references no `secrets` (ADR-0007, M0-REQ-03b).
2. The workflow still tests the Python versions the project claims
   (M0-REQ-03c).
3. Every `ADR-nnnn` cited in `docs/` or the README resolves to a file
   (M0-REQ-04c).

These are cheap and they fail loudly. The third is the one that earns its
keep: documentation citations rot silently, and this project's whole
traceability argument rests on them resolving.

### Coverage

`pytest-cov`, reported as a terminal summary with missing lines, with no
minimum threshold. A threshold invites writing tests to satisfy a number;
the definition of done already requires tests for new behaviour, and a
reviewer can read the report. If coverage becomes something to argue about, a
threshold is a later decision with its own ADR.

## Decisions

| # | Decision | Why |
|---|---|---|
| 1 | Package the project (`bpa` console script), unlike Countersign which runs from source | The brief specifies a command name. A console script also makes the `python -m` and `bpa` paths testable against each other. |
| 2 | `requirements.txt` plus `requirements-dev.txt`, ranges not pins, except ruff | Ruff is pinned exactly because its output *is* the check: a new rule in a patch release would fail CI on untouched code (M0-REQ-02b). Everything else moves. |
| 3 | Explicit ruff rule list | A ruff upgrade cannot silently change what CI enforces (M0-REQ-02c). Copied from Countersign, which had the same reasoning. |
| 4 | `line-length = 100`, `E501` ignored | The formatter wraps code; it leaves long strings and URLs alone, and a lint error on a string nobody can shorten is noise. |
| 5 | No `db` package yet | The first migration is M2's, so the schema arrives under ADR-0004 and ADR-0006 rather than before them. |
| 6 | Capability IDs are `CAP-nn` | The public docs describe capabilities in their own terms (M0-REQ-05c). Same traceability chain, generic wording. |
| 7 | `CLAUDE.md` is tracked, not ignored | Much of this project is built with an agentic assistant, so the instructions it is given are part of the method a reviewer is being asked to judge, not a private detail. It is written to hold no credential and name no private resource, and a test asserts it names no employer. The alternative, keeping it local, hides the most load-bearing document in the workflow. |

## Alternatives considered

| Option | Why not |
|---|---|
| Keep `CLAUDE.md` untracked, with `CONTRIBUTING.md` as the only public ruleset | It is the file that actually steers the work. Hiding it would mean the repository documents a process while concealing how that process is executed. Tracked, it has to stay free of credentials, which is a constraint worth having anyway. |
| Run from source as Countersign does, no packaging | The brief names a `bpa` command. A script shim would work but leaves the module and command versions unable to be checked against each other. |
| Click or Typer for the CLI | A dependency for argument parsing, in a project whose dependency list is part of the review. argparse covers a fixed, small command set. |
| Eager subcommand imports | `bpa --version` would pay for the MCP and Agent SDKs, and a missing optional dependency would break every subcommand rather than one. |
| Hatchling or Poetry | setuptools reads `__version__` from the package with no plugin and no extra concepts. Nothing here needs more. |
| A coverage threshold in CI | Encourages tests written for the number. The definition of done covers the intent; the report covers the visibility. |
| Write the ADRs as each milestone needs them | They would then describe decisions already taken in code. ADR-0001 and ADR-0004 have to constrain M2's schema and M3's connections, so they precede both. |
| Commit M0 straight to `main` | The branch discipline is part of the deliverable (ADR-0009), so it starts at M0. `main` gets a bootstrap commit (licence, ignore list, line endings) and M0 arrives by pull request like every milestone after it. |

## Risks and open questions

- **The `bpa` command needs an install.** A reviewer who runs `pytest` without
  installing the package gets nothing from `src/`. Mitigated by
  `pythonpath = ["src"]` in the pytest config, so the suite runs either way,
  and by the README stating the editable install for the command itself.
- **Python 3.13 in CI before any dependency is added.** It passes trivially
  now. The value is that the matrix exists before M1 adds pydantic, so the
  first incompatibility shows up on the commit that causes it.
- **Open:** whether `requirements.txt` should be split per milestone (an
  `assistant` extra, as Countersign did with
  `requirements-assistant.txt`). Deferred to M6, when the Agent SDK is the
  only heavy, optional dependency and the question has a concrete answer.

## Verification

| Requirement | How it is shown |
|---|---|
| M0-REQ-01a | `test_package.py::test_version_is_a_three_part_string` |
| M0-REQ-01b | `test_cli.py::test_command_and_module_report_the_same_version` |
| M0-REQ-01c | `test_cli.py::test_no_arguments_prints_usage_and_fails`, `::test_help_exits_zero` |
| M0-REQ-01d | `test_cli.py::test_unknown_subcommand_names_it_without_a_traceback` |
| M0-REQ-02a | The suite runs in CI from `requirements-dev.txt` only |
| M0-REQ-02b | `test_project.py::test_ruff_is_pinned_exactly` |
| M0-REQ-02c | `pyproject.toml` `[tool.ruff.lint] select`, read by the same test |
| M0-REQ-02d | The `lint` job |
| M0-REQ-03a | `test_project.py::test_ci_runs_on_every_push` |
| M0-REQ-03b | `test_project.py::test_ci_defines_no_secrets` |
| M0-REQ-03c | `test_project.py::test_ci_tests_the_supported_python_versions` |
| M0-REQ-03d | The `test` job's coverage output |
| M0-REQ-03e | The three `test_project.py` tests above |
| M0-REQ-04a | `docs/adr/0001-*.md` to `0009-*.md` |
| M0-REQ-04b | `docs/traceability.md`, every row `planned` |
| M0-REQ-04c | `test_project.py::test_every_cited_adr_exists` |
| M0-REQ-05a | `README.md` goals and non-goals sections |
| M0-REQ-05b | `README.md` credit line |
| M0-REQ-05c | Read in review; no company name appears in any tracked file |
| M0-REQ-05d | `README.md` status table, updated by each milestone's results commit |
| M0-REQ-06a | `CONTRIBUTING.md` |
| M0-REQ-06b | `.github/pull_request_template.md` |
| M0-REQ-06c | `specs/_templates/` |
| M0-REQ-06d | `CLAUDE.md`, tracked; `test_project.py::test_no_tracked_document_names_an_employer` reads it |
