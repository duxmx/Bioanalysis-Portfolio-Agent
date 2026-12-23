# ADR-0009: Plan-first, spec-driven development with traceability IDs

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-15, CAP-13

## Context

This repository is built largely with an agentic coding assistant, and the
history is part of what it demonstrates. Both facts push the same way: a
written statement of intent before implementation makes scope explicit, lets
the result be checked against the intent, and makes drift visible instead of
quietly absorbed into the code. With an assistant doing much of the typing,
the plan is also the thing that keeps the work reviewable at human speed.

An unplanned milestone tends to end as one large commit that a reviewer can
only accept or reject whole.

## Decision

Each milestone is planned in `specs/m<n>-*/` (requirements, design, tasks) and
the plan is committed and pushed **before any implementation**. Work proceeds
one task at a time, each commit pushed. A `results.md` closes the milestone by
comparing outcome to plan, and then the pull request opens.

Capabilities, requirements, tasks and decisions carry permanent IDs. Commits
cite them in a `Refs:` footer, tests in a `Covers:` docstring line, and pull
requests in their traceability block. Rules: `specs/README.md`.

## Consequences

Each milestone costs a short plan before code and a short analysis after. In
return, scope is agreed before implementation, drift is visible in the
history, and any claim in `docs/traceability.md` can be followed down to the
test that proves it. The specs are also the context an assistant is given at
the start of a milestone, which is the practical reason they stay current.

## Enforced by

- Planned in M0: `.github/pull_request_template.md`, `CONTRIBUTING.md`'s
  definition of done, and `specs/_templates/`.

## Known gaps

Enforcement is by review, not automation. A CI check that commits on feature
branches carry a `Refs:` footer could be added if this drifts.
