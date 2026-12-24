# ADR-0015: A second set of public trials is used for one more test

- **Status:** Accepted
- **Date:** 2026-12-24
- **Traces to:** CAP-04
- **Supersedes:** ADR-0014, where it allows one backtest and one extract

## Context

The first test on real trials (M10) left two gaps: the dates lost to the plan, and the chance of
being late did not beat a simple rule. Its trials have been looked at from every side since, so
nothing tried on them can be believed. The same 2022 copy of the registry has 9,898 trials that
were left out because their sponsor is not classed as industry. Nobody has read their outcomes.

## Decision

- A second extract is committed, of those trials, under every rule of ADR-0014: the same
  columns, sponsors as numbers, never in the store, a frozen copy, no sponsor named.
- The first extract may be used to develop a method. The second is for one test of it.
- After that test the second is spent too. A later method needs records from somewhere else.

## Consequences

- The two sets differ. These sponsors are universities, hospitals and public bodies, so the test
  also asks whether a method carries over to a different kind of sponsor.

## Enforced by

- M11, in `tests/test_forecast_trials.py`: the tests named in ADR-0014, which now cover both
  extracts, and `::test_no_trial_is_in_both_extracts`.

## Known gaps

Nothing but the history of the repository shows how the second set was used. The test was run
twice, because the first run had a defect.
