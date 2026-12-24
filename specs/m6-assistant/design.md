# M6: Assistant - Design

- **Status:** Agreed
- **Implements:** M6-REQ-01 to M6-REQ-07

## Approach

```
src/portfolio_agent/
  assistant.py                     prompt, SDK options, the loop, the outcome
  db/query_log.py                  the append-only connection and its one insert
  db/migrations/0002_query_log.sql
scripts/assistant_dry_check.py     the real SDK against a scripted API
```

`assistant.py` is adapted from Countersign's file of the same name.

## Decisions

- **The process logs, not the server.** The MCP server holds only a read-only
  connection (ADR-0001). The assistant's own process sees every call and result in
  the SDK's messages, and writes the entry when the question ends.
- **The log connection is restricted by SQLite's authorizer** to inserting into
  `query_log`. ADR-0001 says every connection the assistant uses is `mode=ro`, so
  this is an exception to an invariant, and ADR-0011 records it.
- **The server marks a refusal.** A refused call and a crashed one both reach the
  host as an error with some text. The server starts each refusal with `Refused:`.
  Anything else that is an error counts as failed.
- **Full results are stored,** so a figure can be traced after the data is reloaded.
- **Follow-ups resume the session,** one SDK run per question, so the limits apply
  to each. The SDK reports the session's total cost, so the earlier total is
  subtracted.
- **The key must be in `ANTHROPIC_API_KEY`.** A login found on the machine does not
  start a billed run.
- **The prompt is written once here** and not adjusted until M7 has its questions,
  its scoring rules and a separate development set.

## Alternatives considered

| Option | Why not |
|---|---|
| A separate file for the log | Loads and questions would be recorded in two places, with two sets of migrations |
| An entry at the start, completed at the end | Needs an update, which the log forbids |
| Overdue and stalled work left out of `forecast_slip` by default | The person asking what is at risk should see it first |

## Verification

`test_query_*.py` and `test_forecast_slip.py` (REQ-01), `test_db_query_log.py`
(REQ-04), `test_assistant.py` (REQ-02 to 06), the dry check (REQ-02, 03, 04, 07).
