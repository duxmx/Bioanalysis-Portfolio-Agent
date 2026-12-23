# M3: Read-only query layer - Requirements

- **Status:** Shipped (frozen)
- **Traces to:** CAP-02, CAP-03, CAP-09, CAP-11
- **Related ADRs:** ADR-0001, ADR-0002, ADR-0003, ADR-0005

## Problem

The store is clean but nothing can ask it a question. The assistant must get
every number from here, through a connection that cannot write.

## Requirements

### M3-REQ-01: The connection cannot write
- **a** Every write through it fails in SQLite: rows, schema, and the version number.
- **b** It never creates a database. A missing file, an empty store, and an
  older or newer schema are each refused with a message saying what to do.

### M3-REQ-02: Studies
- **a** `list_studies` filters by program, phase, CRO, assay type and status, in any combination.
- **b** `get_study` returns one study with its milestones and quality issues.
- **c** An unknown filter value or study is an error naming the valid values,
  never an empty result.
- **d** A CRO is accepted by ID or any known spelling, and never by similarity.

### M3-REQ-03: CRO oversight
- **a** `overdue_milestones` returns unfinished milestones past their planned end.
- **b** `cro_scorecard` returns studies, on-time rate, slip and duration by
  milestone kind, overdue milestones, sample backlog and quality issues.
- **c** `sample_status` returns counts and backlog, and names studies with no record.

### M3-REQ-04: Portfolio
- **a** `portfolio_summary` groups by program, CRO or assay type. Every study is
  counted once, including any whose CRO is unmapped.
- **b** `data_quality_report` returns what standardization could not map, for the
  newest load or a given snapshot.

### M3-REQ-05: Numbers can be trusted
- **a** Counts, rates and totals are computed in SQL and match an independent
  calculation over the same rows.
- **b** The headline on-time rate is over every milestone due, so overdue work
  counts against it. Each rate comes with its numerator and denominator, and is
  empty when there is nothing to measure, not zero.
- **c** Results state the date they are measured at. It defaults to the data's
  own date, may be earlier, and may not be later.
- **d** One answer reads one state of the store, even if a load commits midway.

### M3-REQ-06: Outside text is marked
- **a** Notes, study names and raw values are returned in fields named `untrusted_*`.

### M3-REQ-07: Usable by hand
- **a** `bpa query <name> [key=value ...]` prints the result as JSON.

## Out of scope

`forecast_slip` (M4), the MCP server (M5) and `query_log` (M6).

## Invariants touched

ADR-0001 becomes enforced at the database here, and ADR-0002 gains its SQL half.
