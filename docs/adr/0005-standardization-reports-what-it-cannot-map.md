# ADR-0005: Standardization reports what it cannot map, and never guesses

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-01, CAP-08

## Context

The input is deliberately messy: one CRO spelled three ways, a project marked
complete with no completion date, dates in the wrong field, duplicate study
records. A standardization pipeline meets each of these and has to choose
between two failure modes.

Guessing hides the mess. If `"northbay bioanalytics inc."` silently becomes
whichever CRO is closest by string distance, the portfolio looks clean, the
aggregate numbers move, and nobody learns that a data-entry convention is
missing at the source. The number is wrong in a way no one will catch,
because the report says nothing happened.

Reporting it is noisier and more useful. The point of the project is to fix
the mess at the source, which needs the mess visible and counted.

## Decision

Mapping is by an explicit alias table, not by fuzzy matching. Every value the
pipeline cannot map lands in `quality_issues` with the snapshot, the source
record, the field, the problem and the raw value, and the study keeps going
with that field unset rather than filled in.

- An unknown CRO spelling is an issue, not a new CRO and not a near match.
- A status that contradicts the dates is recorded as the contradiction, with
  both values, and neither is silently corrected.
- A duplicate study is resolved by a documented rule, and the fact that it
  was a duplicate is recorded.
- The raw value is kept beside the standardized one, always (ADR-0006).

`data_quality_report(snapshot_id)` is a first-class tool, not a debug script,
because "what could the system not read?" is an operational question.

## Consequences

Early runs report a lot of issues, which is the honest state of the input.
Aggregates are computed over what was actually mappable, and the unmappable
count sits next to them, so a reader can judge how much to trust a rate. The
alias table needs maintaining by hand, which is a real cost and also exactly
the artifact `docs/data-standards.md` proposes putting at the source instead.

## Enforced by

- M2: `tests/test_standardize_mapping.py::test_a_near_miss_is_not_matched`, and
  in `tests/test_standardize_pipeline.py`,
  `::test_every_planted_case_is_reported_and_nothing_else_is` and
  `::test_one_defect_gives_one_issue`.

## Known gaps

The alias table is built from the known variants in the fixtures. Real input
would contain spellings nobody anticipated, which is the behavior this ADR
is designed for: they become issues, not wrong answers.
