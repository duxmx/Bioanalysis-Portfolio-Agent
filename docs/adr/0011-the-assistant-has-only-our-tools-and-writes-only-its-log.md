# ADR-0011: The assistant has only our tools, and writes only its own log

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-06, CAP-08, CAP-09, CAP-12
- **Supersedes:** one sentence of ADR-0001, that every connection the assistant
  uses is read-only. The rest of ADR-0001 stands.

## Context

The Claude Agent SDK is Claude Code as a library. By default its model can read
and write files, run commands and load settings from the machine. Each run is
also billed, and a model that keeps calling tools keeps costing money.

ADR-0004 requires a record of every question. Something has to write it, and
ADR-0001 gives the assistant no connection that can.

## Decision

**What the model gets.** One MCP server, this project's, and no built-in tool. No
settings, skills, plugins or other servers are loaded, and anything not allowed is
denied without asking. The session runs in empty temporary folders.

**What a question may cost.** Every question has a turn limit, a cost limit, a time
limit and a limit on the length of one response.

**Who writes the log.** The assistant's process, not the model and not the MCP
server. Its connection carries a SQLite authorizer that allows one thing beyond
reading `query_log`: inserting into it. Any other statement is refused by the
database, including a write to a study.

A billed run starts only when `ANTHROPIC_API_KEY` is set. A login found on the
machine is not used.

## Consequences

- The model still cannot write anything. It can only call tools, and their
  connections are read-only as before.
- One process now holds a connection that can add a row to one table. That is a
  weaker statement than ADR-0001 made, and the price of a log in the same file as
  the data it describes.
- The question, the answer and full tool results are stored. With real data the
  log would need the same protection as the portfolio.

## Enforced by

- `assistant.py` and `db/query_log.py`; `tests/test_assistant.py`, and
  `tests/test_db_query_log.py::test_the_log_connection_can_do_nothing_but_append`.
- `scripts/assistant_dry_check.py`, run by hand, checks the same with the real SDK
  against a scripted API.

## Known gaps

- The cost limit is checked between responses, on the SDK's own estimate, so a
  question can pass it by the cost of one response.
- A process killed outright writes no entry for the question it was working on.
