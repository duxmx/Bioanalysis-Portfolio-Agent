# M2: Standardization and store - Requirements

- **Status:** Shipped (frozen)
- **Traces to:** CAP-01, CAP-07, CAP-08
- **Related ADRs:** ADR-0004, ADR-0005, ADR-0006

## Problem

The two sources disagree with themselves and each other. M3 needs one clean
schema, and a reader needs to see what could not be cleaned.

## Requirements

### M2-REQ-01: A migrated store
- **a** An empty database reaches the current schema; migrating twice changes nothing.
- **b** A newer schema is refused; a failed migration leaves the previous version.
- **c** Foreign keys are enforced, and the migrations ship in the installed package.

### M2-REQ-02: Values map to one vocabulary, or are reported
- **a** Every known CRO spelling resolves to one ID through an explicit table.
- **b** An unknown spelling leaves the CRO unset and is reported. No similarity matching.
- **c** Status, phase, assay type and milestone kind map the same way. A code
  with no agreed meaning is unset and reported.

### M2-REQ-03: Contradictions are recorded, never corrected
- **a** Complete with no end date: both values are kept and reported.
- **b** A study start after its first milestone was due to finish: the start is
  unset and reported, not moved to another field.
- **c** A missing planned date, and a completion after the data's own date, are reported.

### M2-REQ-04: One row per study
- **a** Of two records for one study, the one with more milestones is kept, then
  the lower source ID. The other is reported, with the fields that differ.

### M2-REQ-05: The two systems join on a normalized study ID
- **a** Case, whitespace and a missing hyphen do not prevent a match.
- **b** Studies with no sample record, and sample records with no study, are reported.

### M2-REQ-06: Provenance
- **a** Every source record is stored as it arrived, rejected ones included, and
  every standardized row points to its record and snapshot.
- **b** A load is one transaction with one audit entry per snapshot. A failed
  load leaves nothing behind.
- **c** The audit log refuses UPDATE and DELETE.
- **d** Loading again adds a snapshot; the current views show only the newest.

### M2-REQ-07: Usable and documented
- **a** `bpa standardize` loads the fixtures and prints what could not be mapped.
- **b** `docs/data-standards.md` proposes the source conventions that would
  prevent each kind of problem reported.

### M2-REQ-08: No event is dated after the dataset's own today
- **a** In the fixtures, no milestone is completed and no shipment sent after
  `AS_OF`, and a completed study ends with its last milestone (BUG-001, from M1).

## Out of scope

The read-only connection and query functions (M3), and `query_log` (M6).

## Invariants touched

ADR-0004, ADR-0005 and ADR-0006 become enforced here.
