# ADR-0010: Forecasts use shrunken effects and learn from unfinished work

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

The first version had no effect for a pair, and its backtest was no better than
the plan. It could not represent a CRO that is slow at only one type of work, so
it spread that slowness over everything the CRO does.

## Decision

- A CRO effect, a milestone-type effect and an effect of the pair are estimated
  together and multiplied. Each is shrunk toward no effect when it has few
  examples: as if it had 5 more average ones, or 3 for a pair.
- A milestone under way is used as evidence that it takes at least as long as
  it has taken so far.
- A milestone under way for longer, against its plan, than anything that has
  finished is left out of training and reported as stalled, with no date.
- Every forecast is returned with the evidence it rests on.
- A backtest uses only what was known at each cutoff, and is reported whether
  or not the model beats the plan.

## How this was reached

The pair effect was added after the first backtest was seen, and after looking at
how the generator creates delays, which is by CRO and type. Its settings were
chosen on generated seeds 9000 to 9029 and checked on seeds 5000 to 5029. The
data is synthetic, so this shows that the model suits this generator, and not that
it suits real CROs. The first result is kept in `docs/forecasting.md`.

## Consequences

The fit is iterative rather than a median anyone could check by hand, which is
the price of using the unfinished milestones at all.

## Enforced by

- M4: `tests/test_forecast_model.py`, on data with a known answer, including
  `::test_ignoring_unfinished_work_makes_slips_look_shorter` and
  `::test_work_open_longer_than_anything_finished_is_stalled`; and
  `tests/test_forecast_backtest.py::test_changing_everything_after_a_cutoff_changes_no_forecast`.
  The CI `backtest` job recomputes every result in `docs/forecasting.md`.

## Known gaps

See [`docs/forecasting.md`](../forecasting.md#limits). The main one: the
model has the same shape as the generator that made the data. On real trials
that finished (M10), its dates were worse than the plan's.
