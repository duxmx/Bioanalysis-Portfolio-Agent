# ADR-0010: Forecasts use separate effects and learn from unfinished work

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-04

## Context

A forecast here rests on about 120 finished milestones across 8 CROs and 6
milestone types. Most pairs of the two have three or fewer examples, so a
ratio per pair would mostly be noise.

Finished milestones are also a biased sample. The slowest work is the work
still open, so a model trained on finished milestones alone learns that slips
are shorter than they are.

## Decision

- A CRO effect and a milestone-type effect are estimated separately and
  multiplied. Each is shrunk toward no effect when it has few examples.
- A milestone under way is used as evidence that it takes at least as long as
  it has taken so far.
- Every forecast is returned with the evidence it rests on.
- A backtest uses only what was known at each cutoff, and is reported whether
  or not the model beats the plan.

## Consequences

A CRO that is slow at only one type of work has that spread over all its work.
The fit is iterative rather than a median anyone could check by hand, which is
the price of using the unfinished milestones at all.

## Enforced by

- M4: `tests/test_forecast_model.py`, on data with a known answer, including
  `::test_ignoring_unfinished_work_makes_slips_look_shorter`; and
  `tests/test_forecast_backtest.py::test_changing_everything_after_a_cutoff_changes_no_forecast`.

## Known gaps

See [`docs/forecasting.md`](../forecasting.md#limits). The main one: work that
is very late is forecast to finish soon, when it may have stalled.
