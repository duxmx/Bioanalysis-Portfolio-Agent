# M0: Foundation - Requirements

- **Status:** Shipped (frozen)
- **Traces to:** CAP-05, CAP-07, CAP-08, CAP-13, CAP-15
- **Related ADRs:** ADR-0001 to ADR-0009

## Problem

Nothing exists yet. Before any portfolio data is standardized or any tool is
registered, the project needs the frame that every later milestone is judged
against: a package that imports, a suite that runs, a linter whose version is
pinned, CI that proves both on every push with no credentials, and the written
decisions the rest of the work must not break.

Doing this first is not ceremony. The invariants in ADR-0001 to ADR-0008
constrain the schema (M2), the query layer (M3) and the assistant (M6); if
they are written after those are built they describe what happened rather than
decide it. Likewise the capability IDs: `docs/traceability.md` is the spine
every later claim hangs from, so it exists before there is anything to claim.

This milestone serves CAP-15 (project management improvement) directly: the
way this project is run is itself part of what it demonstrates.

## Requirements

### M0-REQ-01: An installable package with a working command

WHEN the project is installed from source THE SYSTEM SHALL expose the
`portfolio_agent` package and a `bpa` command that reports its version and
its subcommands.

- **M0-REQ-01a** `import portfolio_agent` succeeds and `__version__` is a
  three-part version string.
- **M0-REQ-01b** `bpa --version` prints that same version, and
  `python -m portfolio_agent --version` prints it too, so the command and the
  module entry point cannot drift apart.
- **M0-REQ-01c** `bpa` with no arguments prints usage and exits non-zero;
  `bpa --help` prints usage and exits zero.
- **M0-REQ-01d** An unknown subcommand exits non-zero with a message naming
  the unknown command, not a traceback.

### M0-REQ-02: A suite and a linter that behave the same locally and in CI

WHEN a contributor runs the checks locally THE SYSTEM SHALL run the same
checks, at the same versions, that CI runs.

- **M0-REQ-02a** `pytest` collects and passes from a clean clone with only
  `requirements-dev.txt` installed.
- **M0-REQ-02b** The ruff version is pinned exactly in `requirements-dev.txt`,
  so a ruff release cannot change what CI enforces without a commit.
- **M0-REQ-02c** The ruff rule set is listed explicitly in `pyproject.toml`
  rather than inherited from ruff's defaults, for the same reason.
- **M0-REQ-02d** `ruff check .` and `ruff format --check .` pass.

### M0-REQ-03: CI on every push, with no credentials

WHEN a commit is pushed to any branch THE SYSTEM SHALL lint and test it
without any secret, network access or API key (ADR-0007).

- **M0-REQ-03a** The workflow runs on push to every branch and on pull
  requests to `main`.
- **M0-REQ-03b** The workflow file contains no reference to `secrets`.
- **M0-REQ-03c** Tests run on Python 3.11 and 3.13, the oldest supported and
  the newest the dependencies allow.
- **M0-REQ-03d** Coverage is measured and reported in the run's output.
- **M0-REQ-03e** A test asserts 03a to 03c by reading the workflow file, so
  a later edit that drops a Python version or adds a secret fails the suite
  rather than passing quietly.

### M0-REQ-04: The decisions that constrain every later milestone

WHEN a later milestone is designed THE SYSTEM SHALL have its invariants
already written down, numbered and citable.

- **M0-REQ-04a** ADR-0001 to ADR-0009 exist, each with context, decision,
  consequences and an `Enforced by` section naming the milestone and the test
  that will prove it.
- **M0-REQ-04b** `docs/traceability.md` lists every capability ID with its
  status and the evidence, and no row is marked done.
- **M0-REQ-04c** A test asserts every ADR referenced from
  `docs/traceability.md` or the README exists as a file, so a citation cannot
  rot.

### M0-REQ-05: A README that states the non-goals as prominently as the goals

WHEN a reader opens the repository THE SYSTEM SHALL tell them what the
project is, what it deliberately is not, and that all data is synthetic.

- **M0-REQ-05a** The README states the one-line pitch, the goals, and the
  non-goals from the brief: no real data, no live Workfront instance, no
  writes to any source system, not validated software, and the model does not
  compute.
- **M0-REQ-05b** The README credits the architecture patterns reused from the
  Countersign project.
- **M0-REQ-05c** The README describes the problem generically and names no
  company, team or role.
- **M0-REQ-05d** The README's status section says plainly which milestones are
  built and which are not, and is accurate at every commit.

### M0-REQ-06: The engineering rules a contributor is held to

WHEN a change is proposed THE SYSTEM SHALL state publicly how it is worked:
the invariants, the plan-first workflow, the commit convention and the
definition of done.

- **M0-REQ-06a** `CONTRIBUTING.md` carries the invariants, the workflow
  (ADR-0009), the commit convention and the definition of done.
- **M0-REQ-06b** `.github/pull_request_template.md` asks for the requirement
  and task IDs covered, the invariants affected and the known gaps.
- **M0-REQ-06c** `specs/_templates/` holds the four spec documents a
  milestone starts from.
- **M0-REQ-06d** `CLAUDE.md` states the same ground for a coding assistant,
  is tracked, and contains no credential and no reference to a private
  resource.

## Out of scope

- Any connector, schema, query, tool or model call. M1 onward.
- The database itself: no migrations, no `db` package. M2 writes the first
  migration, and it must be the first, so the schema arrives under the
  invariants rather than before them.
- Dependency lock files with hashes. Ranges in `requirements.txt` for now; a
  lock arrives when the dependency set stops moving.
- `docs/data-standards.md`, `docs/forecasting.md`, `docs/mcp.md`,
  `docs/evaluation.md`: each is written by the milestone that earns it.

## Invariants touched

M0 writes ADR-0001 to ADR-0009 and breaks none of them, having no behaviour
to break them with. Two are load-bearing on this milestone's own output:

- **ADR-0007 (zero credentials)** is established here. The CI workflow
  defines no secrets, and M0-REQ-03e makes that a tested property rather than
  a habit.
- **ADR-0009 (plan first)** is established here and applies to M0 itself:
  this spec was committed and pushed before any code in the milestone.
