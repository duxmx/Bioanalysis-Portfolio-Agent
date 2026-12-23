# M2: Standardization and store - Design

- **Status:** Agreed
- **Implements:** M2-REQ-01 to M2-REQ-08

## Approach

```
src/portfolio_agent/
  db/              connection, audit, errors, migrations (from Countersign)
  standardize/
    reference.py   the hand-kept CRO aliases and vocabularies
    mapping.py     pure functions: raw value in, value or problem out
    pipeline.py    both batches in, one transaction out
```

## Decisions

- **Snapshots accumulate.** Rows are keyed by snapshot, and `current_*` views
  select the newest per source. M3 reads the views.
- **`source_records` keeps every raw record as JSON.** Stronger than keeping
  only the rejected values, and it makes any mapping reviewable (ADR-0006).
- **The alias table is written by hand,** not imported from the generator. A
  table derived from the generator would agree with it by construction.
- **`snapshots.as_of` is the date the data describes;** `taken_at` is when it
  was loaded. M3 defaults to `as_of`.
- **No WAL,** unlike Countersign. Reading a WAL database can create files beside
  it, which does not suit a `mode=ro` reader. There is one occasional writer.
- **A misplaced date is unset, not moved.** Where it belongs is a guess (ADR-0005).

## Alternatives considered

| Option | Why not |
|---|---|
| Replace the rows on each load | Loses the state an earlier answer was based on. |
| Lower-case and strip suffixes from CRO names | A rule nobody can review name by name; a table can be read. |
| Pick the most recently edited duplicate | The source shape used here has no edit date. |

## Verification

`test_db_schema.py` (REQ-01), `test_db_audit.py` (REQ-06c),
`test_standardize_mapping.py` (REQ-02, 05a), `test_standardize_pipeline.py`
(REQ-02 to 07), `test_generator.py` (REQ-08), CI `install` job (REQ-01c).
