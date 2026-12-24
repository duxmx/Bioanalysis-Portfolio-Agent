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

- Planned in M10: a test that the extract has only the allowed columns, and that nothing
  but the backtest reads it.

## Known gaps

None yet.
