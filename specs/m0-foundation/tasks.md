# M0: Foundation - Tasks

One or more commits per task, each pushed. Tick a task in the commit that
completes it.

- [x] **M0-T01** Decisions and the traceability spine: ADR template,
      ADR-0001 to ADR-0009, `docs/traceability.md` with every capability
      `planned`, `specs/README.md` and `specs/_templates/`, and this spec
      (M0-REQ-04, M0-REQ-06c)
- [ ] **M0-T02** Package skeleton: `pyproject.toml` with the pinned ruff and
      explicit rule set, `requirements.txt`, `requirements-dev.txt`,
      `src/portfolio_agent/__init__.py` with `__version__` (M0-REQ-01a,
      M0-REQ-02b, M0-REQ-02c)
- [ ] **M0-T03** The `bpa` command: `cli.py` with the subcommand registry,
      `__main__.py`, and `tests/test_cli.py` covering version, usage, help and
      an unknown subcommand (M0-REQ-01b, M0-REQ-01c, M0-REQ-01d)
- [ ] **M0-T04** CI: `.github/workflows/ci.yml` (lint and test jobs, no
      secrets, Python 3.11 and 3.13, coverage), `.github/dependabot.yml`,
      `.github/pull_request_template.md` (M0-REQ-03, M0-REQ-06b)
- [ ] **M0-T05** `tests/test_project.py`: the repository's own invariants,
      asserted against the workflow file and the ADR citations (M0-REQ-03e,
      M0-REQ-04c, M0-REQ-02b)
- [ ] **M0-T06** `README.md` with the pitch, goals, non-goals, status table
      and the Countersign credit; `CONTRIBUTING.md` with the invariants,
      workflow and definition of done (M0-REQ-05, M0-REQ-06a)
- [ ] **M0-T07** `results.md`, then the pull request (ADR-0009)
