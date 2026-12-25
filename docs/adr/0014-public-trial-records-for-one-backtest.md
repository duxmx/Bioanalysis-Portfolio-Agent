# ADR-0014: Public trial records are used for one backtest, and nowhere else

- **Status:** Accepted
- **Date:** 2026-12-24
- **Traces to:** CAP-04
- **Supersedes:** ADR-0008, where it says that no data here is real, for this one use

## Context

The forecaster has been tested only on data from the generator it was improved against
(ADR-0010). Only real plans and real outcomes can say more. ClinicalTrials.gov publishes
both, for whole trials. They are not bioanalytical milestones, but they are real work with
a planned end, run by named organizations.

## Decision

- A small extract of public ClinicalTrials.gov records is committed for the backtest.
- It holds a registry number, a phase, a status and three dates. Sponsors are replaced by
  numbers. It has no names, contacts, locations or free text.
- It is never loaded into the store, so no page, tool or answer can show it.
- Its sources, the dates it was processed and what was changed are written beside it. It is a
  frozen copy.
- No sponsor is named in a result or a document.

## Consequences

- "All data is synthetic" stays true of everything a visitor sees, and is no longer true
  of the whole repository. The documents have to say so.
- A registry number leads to the public record and so to the sponsor. That is what lets
  somebody check the extract.

## Enforced by

- M10, in `tests/test_forecast_trials.py`:
  `::test_the_extract_has_only_the_allowed_columns_and_no_names`,
  `::test_only_the_backtests_read_the_extracts` and
  `::test_the_description_credits_its_sources_and_says_it_is_frozen`.

## Known gaps

That no document names a sponsor was checked by reading, and no test does it.
