# CLAUDE.md

Context for a coding assistant working in this repository. Read this before
making changes.

This file is tracked on purpose. Much of this project is built with an agentic
assistant, so the instructions it is given are part of the engineering method
rather than a private detail, and a reviewer should be able to read them. It
holds no credentials and names no private resource; it never should.
[`CONTRIBUTING.md`](CONTRIBUTING.md) is the same ground stated for a human
contributor, and the two are kept in step.

## 1. What this is

**Bioanalysis Portfolio Agent: a governed, read-only agent over bioanalytical
portfolio data.** Messy, Workfront-shaped study records and a second
sample-tracking system are standardized into one schema, loaded into SQLite,
and exposed as read-only tools that a model may call but never write through.
It forecasts milestone slip, and it is benchmarked on a labeled question set
before anything relies on it.

All data the agent uses is synthetic. The one exception in the repository is two
extracts of public trial records that only the backtests read (ADR-0014, ADR-0015). Nothing
here is validated software and it makes no regulatory compliance claim.

Author: Maddux Taukave-Castro.

### Push back

The plans and decision records here are reasoned defaults, not law. If a
requirement looks misordered, an invariant over- or under-specified, or
existing code wrong, say so and propose the alternative. Flagging a flawed
assumption is worth more than implementing it faithfully.

### The honesty rule

Everything claimed in the README, the docs or an interview must be true of the
code.

- No README or doc claim the code does not implement.
- No requirement or traceability row marked done until its tests pass.
- Anything mocked, stubbed or untested against a live system says so, in the
  README and in the relevant docstring.
- If something was worked around rather than solved, say so plainly. A known
  gap that is written down is fine. A silent one is not.

## 2. Where things are

| What | Where |
|---|---|
| Capabilities and the evidence matrix | `docs/traceability.md` |
| Decisions and invariants | `docs/adr/` |
| How the parts fit together | `docs/architecture.md` |
| Terms, and known limits | `docs/glossary.md`, `docs/limitations.md` |
| Milestone plans and results | `specs/m<n>-*/` |
| How a milestone is worked | `specs/README.md` |
| Code | `src/portfolio_agent/` |
| Tests | `tests/` |
| Labeled question set | `evaluation/` (from M7) |
| Manual checks against a live model | `scripts/` (from M7) |

## 3. Invariants

ADR-0001 to ADR-0008. If a change would break one, stop and flag it. Changing
one means a superseding record, never an edit.

1. The agent reads, and cannot write, enforced at the database (ADR-0001).
2. The model never computes a number (ADR-0002).
3. Text inside the data is data, never instructions (ADR-0003).
4. The audit log is append-only, enforced by the database (ADR-0004).
5. Standardization reports what it cannot map, and never guesses (ADR-0005).
6. Original values are kept beside standardized ones (ADR-0006).
7. The project runs and is tested with zero credentials (ADR-0007).
8. Synthetic data is deterministic, and never real (ADR-0008). Public trial
   records are used for two backtests and nowhere else (ADR-0014, ADR-0015).

The three worth restating, because they are the ones a plausible-looking
change breaks:

- **Never let a tool write.** Not a "safe" write, not a cache, not a
  last-queried timestamp. The connection the tools hold is `mode=ro` and the
  write would fail anyway; a tool that tries is a design mistake to raise, not
  to work around.
- **Never compute in a prompt.** If an answer needs a number the tools do not
  return, the fix is a tool or a SQL change, not a model that adds up rows.
- **Never fuzzy-match a CRO name.** An unmapped spelling is a
  `quality_issues` row, not a near match. Guessing hides the mess the project
  exists to surface.

## 4. Milestones

Each is planned in `specs/` before it is built. Order is a plan, not a law.

| Milestone | Scope | Capabilities |
|---|---|---|
| M0 Foundation | package, CI, decision records, traceability | CAP-15 |
| M1 Connectors and synthetic data | two Protocols, mocks, contract tests, deterministic generator | CAP-07, CAP-14 |
| M2 Standardization and store | migrations, aliases, normalization, `quality_issues`, audit log | CAP-01, CAP-08 |
| M3 Read-only query layer | the query functions on a `mode=ro` connection | CAP-02, CAP-03, CAP-09, CAP-11 |
| M4 Forecasting | model, baseline, backtest | CAP-04 |
| M5 MCP server | tools with read-only annotations | CAP-12 |
| M6 Assistant | Agent SDK session, system prompt, query log | CAP-06, CAP-10 |
| M7 Evaluation and V1 | labeled set, scorer, live run, `v1.0.0` | CAP-05 |
| M8 Web front end | a read-only portfolio page, a local chat page, a public demo with no key | CAP-03, CAP-06, CAP-10 |
| M9 Documentation and polish | three audience docs, glossary, limitations, screenshots | CAP-13, CAP-14 |
| M10 Forecasts on real records | backtest on public ClinicalTrials.gov data | CAP-04 |
| M11 The two forecast gaps | a second method, one test on fresh trials, `v1.1.0` | CAP-04 |

The project is closed after M11. Not built: an OpenAI tool-use version of the assistant scored on
the same questions, or a snapshot-to-snapshot change report.

### Reuse Countersign, and say so

From M1 on, copy and adapt the modules from the Countersign project beside
this one (`../countersign`) rather than rewriting them: `connectors/`, `db/`,
`mcp/`, the assistant setup and the evaluation harness. It is read-only
reference; never change anything in it.

Every adapted module names its source in its docstring, like this:

```python
"""...

Adapted from Countersign's ``src/countersign/connectors/errors.py``.
"""
```

Adapt rather than transplant: this project is read-only, so anything in the
original that exists to make a write safe has no counterpart here, and
dropping it is a decision worth a line of comment. The README credits the
reuse.

### Keep the specs lean

M0's plan and analysis ran long. From M1 on, a spec is requirements and the
tests that check them, not an essay:

- `requirements.md`: the requirements and their acceptance criteria. Only a
  short problem statement, and no restatement of what the capability means.
- `design.md`: the approach, the decisions worth arguing about, and the
  alternatives actually rejected. Skip the table if there is nothing to put
  in it.
- `results.md`: the outcome table, where the plan changed, and the gaps. The
  evidence column carries the argument; the prose does not need to repeat it.

Reasoning that holds for the whole project belongs in a decision record,
where it is written once, and not in each spec that touches it. Working,
tested code is the deliverable; the spec exists to make it reviewable, not to
be read for its own sake.

## 5. Git workflow

The commit history is part of the deliverable. A reviewer will read it.

**Plan first, then work, pushing both** (ADR-0009):

1. Branch `feat/m<n>-<slug>`. Commit the plan (`docs(specs): plan M<n> ...`)
   and **push before writing code**.
2. One task at a time. Commit at every working checkpoint where tests pass,
   and **push after every commit**. Never batch a milestone into one commit.
3. Write `results.md`, commit and push, then open the pull request. The
   author reviews it. Merge only once the author has approved that pull
   request, never on your own judgment that the work looks finished, and
   always with a merge commit so the branch stays visible in the history.

Branch prefixes: `feat/`, `fix/`, `docs/`, `test/`, `refactor/`, `chore/`.

**Commit messages:** Conventional Commits, imperative, subject under 72
characters, no trailing period. The body explains why, not what. Spec work
ends with a `Refs:` footer (`Refs: M2-REQ-03, M2-T04`).

**No attribution.** No `Co-Authored-By:` trailers, no "generated with"
footers, no tool names in commit messages, pull request titles or
descriptions. Check before pushing: `git log -1 --format=%B`.

Never force-push `main`. Never commit `.env`, databases, keys or tokens; if a
secret is committed, rotate it, because removing it from history is not
enough.

## 6. Conventions

**Code:** Python 3.11+. `from __future__ import annotations` in modules. Type
hints on public functions. pydantic for anything crossing a trust boundary
(connector output, model output, tool arguments). Docstrings explain why, not
what. No bare or blind `except`; a deliberate catch-all at a system boundary
carries a `# noqa: BLE001 <reason>`. SQL is hand-written in the query layer,
and aggregation happens there rather than in a prompt.

**Tests:** every bug fix ships with a regression test in the same commit.
Tests name the behavior (`test_a_complete_study_with_no_end_date_is_an_issue`),
and spec tests carry a `Covers:` docstring line. No network, no API key and no
live system. The suite only grows.

**Docs:** update `docs/traceability.md` when a status changes, and a decision
record's `Enforced by` when its milestone lands. No em dashes in prose. The
public documents describe the problem generically and name no company.

**US spelling throughout**, in prose, code, comments and identifiers:
`program`, `labeled`, `behavior`, `judgment`, `analyze`, `license`, `center`,
`modeling`, `defense`, `artifact`, the `-ize` and `-yze` endings, and a single
`l` in `labeled`, `modeled`, `canceled`. The audience is a US team.

`BRITISH_SPELLINGS` in `tests/test_project.py` is the authoritative list, and
the test fails on any of them. It is the only place the British forms are
written down, because a rule that spelled out what it bans would trip its own
check.

## 7. Commands

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows
pytest
ruff check .
ruff format .
```

## 8. Definition of done

1. `pytest`, `ruff check .` and `ruff format --check .` pass.
2. New behavior has tests, including failure cases, with `Covers:` lines.
3. Still runs with zero credentials, no network and no live system.
4. No invariant broken, or a superseding record explains the change.
5. README, docs, `Enforced by` sections and `docs/traceability.md` updated,
   and nothing claims what the code does not do.
6. Task ticked in `tasks.md`; commit has a `Refs:` footer and no attribution.
7. Pushed.
