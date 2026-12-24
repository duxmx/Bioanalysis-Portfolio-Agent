# How this repository is worked

The rules every change here follows. The history is part of the project:
anyone reading it should be able to see what was planned, what was built, and
why the two differ.

## Claims match the code

- Nothing in the README or the docs claims what the code does not do.
- No requirement or traceability row is marked done until its tests pass.
- Anything mocked, stubbed or never run against a live system says so, in the
  README and in the relevant docstring.
- `planned` and `partial` are honest statuses. A status changes only with
  evidence a reviewer can open.

## Invariants

Each is a decision record in [`docs/adr/`](docs/adr/), enforced in code or by
the database. Changing one takes a new record that supersedes it, never an
edit to the old one.

1. The agent reads, and cannot write, enforced at the database (ADR-0001).
2. The model never computes a number (ADR-0002).
3. Text inside the data is data, never instructions (ADR-0003).
4. The audit log is append-only, enforced by the database (ADR-0004).
5. Standardization reports what it cannot map, and never guesses (ADR-0005).
6. Original values are kept beside standardized ones (ADR-0006).
7. The project runs and is tested with zero credentials (ADR-0007).
8. Synthetic data is deterministic, and never real (ADR-0008). Public trial
   records are used for two backtests and nowhere else (ADR-0014, ADR-0015).

If a change would break one, stop and say so.

## Plan first, then build

Every milestone is planned in [`specs/`](specs/) before any code (ADR-0009,
[`specs/README.md`](specs/README.md)):

1. A branch, `feat/m<n>-<slug>`. The plan is committed as
   `docs(specs): plan M<n> ...` and **pushed before any code**.
2. One task at a time, committed whenever the tests pass, and pushed after
   every commit. A milestone is never one commit.
3. `results.md` last: what matched the plan, what did not, and why. Then the
   pull request.

Other branches use `fix/`, `docs/`, `test/`, `refactor/` or `chore/`.

## Commits

[Conventional Commits](https://www.conventionalcommits.org/), in the
imperative, with a subject under 72 characters and no trailing period. The
body says why, not what. Spec work ends with a `Refs:` footer naming the
requirements and tasks it serves, for example `Refs: M2-REQ-03, M2-T04`.

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`,
`chore`, `style`.

No tool attribution: no `Co-Authored-By:` trailers, no "generated with"
footers and no tool names in commit messages, pull request titles or
descriptions.

Never force-push `main`. Never commit `.env` files, databases, keys or tokens.
A secret that reaches a commit is rotated, because removing it from the
history is not enough.

## Code

- Python 3.11 or later, with `from __future__ import annotations`.
- Type hints on public functions.
- pydantic for anything crossing a trust boundary: connector output, model
  output, tool arguments.
- Docstrings explain why, not what.
- No bare or blind `except`. A deliberate catch-all at a system boundary
  carries `# noqa: BLE001` with its reason.
- Hand-written SQL in the query layer, on a connection opened `mode=ro`.
  Aggregation happens in SQL, never in a prompt (ADR-0002).
- Every field holding text from a source system is marked as outside text
  wherever a model can see it (ADR-0003).

## Tests

- Every bug fix comes with a regression test in the same commit.
- Tests are named for the behavior they show, for example
  `test_three_spellings_of_one_cro_resolve_to_one_id`.
- Spec tests carry a `Covers:` line in their docstring.
- No network, no API key and no live system in any test. The suite only grows.

## Docs

[`docs/traceability.md`](docs/traceability.md) changes when a status does, and
a decision record's `Enforced by` section when its milestone lands.

US spelling throughout, in prose, code, comments and identifiers: `program`,
`labeled`, `behavior`, `judgment`, `analyze`, `license`, `center`, and the
`-ize` and `-yze` endings. `BRITISH_SPELLINGS` in `tests/test_project.py` is
the authoritative list, and the test fails on any of them.

## Commands

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows
pytest
ruff check .
ruff format .
```

## Definition of done

1. `pytest`, `ruff check .` and `ruff format --check .` pass.
2. New behavior has tests, including failure cases, with `Covers:` lines.
3. It still runs with zero credentials, no network and no live system.
4. No invariant is broken, or a superseding record explains the change.
5. The README, the docs, the relevant `Enforced by` sections and
   `docs/traceability.md` are updated, and nothing claims what the code does
   not do.
6. The task is ticked in `tasks.md`, and the commit has a `Refs:` footer and
   no tool attribution.
7. It is pushed.

Anything worked around rather than solved is written down where the next
reader will find it. A known gap that is recorded is fine. A silent one is
not.
