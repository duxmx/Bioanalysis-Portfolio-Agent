# ADR-0004: The audit log is append-only, enforced by the database

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-08

## Context

Two questions need answering later, about events that have already happened:
where did this number come from, and what did the assistant do with this
study? An audit trail answers them only if it cannot be tidied up afterwards.
A log that code can edit records what the code was last willing to admit.

Regulated laboratories solve this with contemporaneous records that are
corrected by addition, never by overwriting: the original entry stays, and
the correction sits beside it with its own timestamp and author.

## Decision

Two append-only tables, with the rule enforced by SQLite triggers in the
migration rather than by convention in the data layer:

- `audit_log` records loads and standardization runs: who, what, which
  record, when.
- `query_log` records the assistant's work: session, question, the tool calls
  it made, the answer, the model.

`BEFORE UPDATE` and `BEFORE DELETE` triggers on both `RAISE(ABORT, ...)`. The
rule then holds for any code touching the file, including code written later
by someone who has not read this ADR, and including a direct `sqlite3` shell.

An audit entry is written in the same transaction as the change it records,
so the two commit or roll back together. A log entry that survives a rolled
back change would be a lie, and a change that commits without its entry would
be invisible.

## Consequences

A mistake in the log is corrected by appending, which means the log grows and
never shrinks. Reading a record's history means reading forward through its
entries. Both are acceptable at this scale, and both are the behavior the
practice is supposed to produce.

## Enforced by

- M2: `BEFORE UPDATE` and `BEFORE DELETE` triggers in
  `db/migrations/0001_initial.sql`, and a `BEFORE INSERT` trigger that refuses
  an ID already in the log, because `INSERT OR REPLACE` skips the delete
  trigger. `tests/test_db_audit.py::test_an_entry_cannot_be_changed_or_removed`
  and `::test_an_entry_cannot_be_replaced`.
- M6: the same three triggers on `query_log`, in
  `db/migrations/0002_query_log.sql`;
  `tests/test_db_query_log.py::test_an_entry_cannot_be_changed_removed_or_replaced`.

## Known gaps

Triggers protect the rows. Anyone with the file can still delete the file.
Protecting against that is backup and filesystem permissions, not schema.
