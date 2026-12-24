# ADR-0006: Original values are kept beside standardized ones

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-01, CAP-08

## Context

Standardization is lossy by construction. Three spellings become one CRO ID;
a date that cannot be right is left out; a contradictory
status is recorded as contradictory. Each of those is a judgment this code
made about someone else's record, and each could be wrong.

If only the result is stored, the judgment cannot be reviewed. A project
manager who disagrees that `"NorthBay Bio"` is the same organization as
`"Northbay Bioanalytics"` has nothing to point at, and no way to check what
the record said before this pipeline touched it.

Regulated laboratories describe the properties a record needs under the
acronym **ALCOA+**: attributable, legible, contemporaneous, original,
accurate, and then complete, consistent, enduring and available. Two of those
bear directly here. *Original* means the first capture of the value survives.
*Attributable* means every record says where it came from.

This project borrows those ideas because they are good engineering for data
whose provenance matters. **It makes no compliance claim.** It is not
validated software, it holds no real data, and nothing here should be read as
meeting a regulatory requirement.

## Decision

Every standardized record carries its provenance, and every lossy mapping
keeps the input:

- Each standardized row keeps the identifier the source system used and
  `snapshot_id`, the load it came from. The identifier is `source_id` in
  `studies` and `sample_counts`, and `milestone_id` in `milestones`.
- `cro_aliases` keeps every known spelling, mapped to its canonical CRO, so
  the mapping is a readable table rather than a decision buried in code. An
  unknown spelling goes to `quality_issues` instead, and joins the table only
  when a person adds it.
- `quality_issues` keeps `raw_value`: the value exactly as it arrived
  (ADR-0005).
- `snapshots` records when each load happened and how many records it held,
  so a figure can be tied to the state of the source at a point in time.
- Audit entries are written as the work happens, in the same transaction
  (ADR-0004).

## Consequences

Any standardized value can be traced back to the raw record and the load that
produced it, and the alias table can be reviewed by someone who knows the
CROs better than the code does. The cost is wider tables and more writes per
record, which at this scale is nothing.

## Enforced by

- M2: every source record is stored in `source_records`, and `record_id` and
  `snapshot_id` are `NOT NULL` on the standardized tables;
  `tests/test_standardize_pipeline.py::test_every_row_traces_to_the_record_as_it_arrived`
  and `::test_a_rejected_record_is_stored_and_reported`.
- Planned in M9: `docs/adr` and the README state the no-compliance-claim
  position in the same words.

## Known gaps

Provenance reaches back to the snapshot, not into the source system's own
history. If a value changed in the source between two loads, this project can
show that the two snapshots differ, not who changed it there or why.
