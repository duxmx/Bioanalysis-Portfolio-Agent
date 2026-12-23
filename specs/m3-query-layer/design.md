# M3: Read-only query layer - Design

- **Status:** Agreed
- **Implements:** M3-REQ-01 to M3-REQ-07

## Approach

```
src/portfolio_agent/query/
  connection.py   open_read_only(): mode=ro, schema checked, never migrated
  errors.py       errors whose text tells the caller what to ask instead
  models.py       pydantic results, which become the MCP tool schemas in M5
  queries.py      the SQL, one function per question
```

New code. Countersign has no counterpart to adapt, except its schema check.

## Definitions

| Term | Meaning |
|---|---|
| Finished | status is complete, with an actual end on or before the as-of date |
| Due | planned end before the as-of date, and either finished or overdue |
| On time | finished on or before the planned end |
| `on_time_rate` | **the headline rate:** due and on time / due. Overdue work counts against it |
| `on_time_rate_of_finished` | finished and on time / finished. Ignores overdue work, so it can flatter |
| Slip | actual end minus planned end, in days. Early is negative. **Averages cover finished milestones only,** so they understate slip while late work is open |
| Duration | actual end minus **planned** start. The source has no actual start |
| Overdue | planned end before the as-of date and not finished. Excludes stopped studies, and includes studies on hold, marked as such |
| Backlog | samples received and not yet analyzed |

A milestone whose outcome is unknown, such as complete with no end date, is in
neither rate. It is reported as a quality issue.

## Decisions

- **The headline rate counts unfinished late work.** Measured over finished
  milestones only, a CRO could raise its rate by leaving late work open.

- **An unknown value is an error, not an empty list.** "No studies at Northbey"
  reads as a fact about the portfolio when it is a typo.
- **Counts are returned beside lists,** so a model never counts rows (ADR-0002).
- **A later as-of date is refused.** The data says nothing about it. Projecting
  forward is the forecaster's job (M4).
- **Lists omit study names and notes.** Only `get_study` returns them, which
  keeps outside text out of most answers (ADR-0003).

## Known limit, accepted

An earlier as-of date is answered from dates. Statuses are not rewound, so a
study stopped since then is excluded from that earlier date too.

## Verification

`test_query_connection.py` (REQ-01, 05d), `test_query_studies.py` (REQ-02, 06),
`test_query_oversight.py` (REQ-03, 04, 05), `test_cli.py` (REQ-07).
