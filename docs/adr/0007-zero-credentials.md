# ADR-0007: The project runs and is tested with zero credentials

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-05, CAP-07

## Context

Two source systems, an MCP server and a model-driven assistant are all places
a credential could become load-bearing. If the suite needs an API key, CI
needs a secret, the secret needs an owner, and a reviewer cloning the
repository cannot run anything. Worse, a test that only passes with a key
tends to become a test nobody runs.

## Decision

Everything in `pytest` runs with no API key, no network and no live system.
Both connectors are mocks over committed fixtures. The assistant is exercised
against a scripted fake model. The CI workflow defines no secrets at all, so
a test that needs one fails visibly in CI rather than being quietly skipped.

A real model is used in exactly one place: a **live run** performed by hand
and written up in `docs/evaluation.md` with its date, model and results. It
is evidence, not a gate.

## Consequences

Anyone can clone the repository and get a green suite. The suite cannot
catch what only a real model or a real API does, which is what the recorded
live run is for, and the write-up says plainly which results came from which.
A step that needs a secret is a design change rather than a workflow edit.

## Enforced by

- M0: `.github/workflows/ci.yml` with no `secrets` reference.
- M7: the evaluation harness runs in CI against a scripted model
  (`tests/test_evaluation_run.py`). The live run is a separate script, run by hand.

## Known gaps

Nothing automated stops a future workflow edit from adding a secret. It would
be visible in review, which is the control.
