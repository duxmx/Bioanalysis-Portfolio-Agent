# ADR-0001: The agent reads, and cannot write, enforced at the database

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-09

## Context

The assistant answers questions about regulated bioanalytical programs. A
model that can change study records is a model that can quietly corrupt the
record a human decision rests on, and text inside the data can try to make it
do exactly that (ADR-0003).

Three things could carry the read-only rule, and they are not equal:

1. **The system prompt.** Wording. A model can be argued out of wording.
2. **Tool annotations.** `readOnlyHint` is a hint to the *host*, declared by
   the server about itself. A host may show it to a user or skip a
   confirmation on it; nothing in the protocol makes a tool so annotated
   actually read-only. A tool that writes and claims `readOnlyHint=True` is
   simply lying, and only its own code would know.
3. **The connection.** SQLite's `mode=ro` URI makes the file unwritable
   through that handle. The attempt fails in the driver, below any Python
   this project or a model could reach.

## Decision

All three, in that order of trust, and the database is the one that counts.

- Every connection the query layer, the MCP server and the assistant use is
  opened with `file:<path>?mode=ro`. A write through it raises
  `sqlite3.OperationalError`. It also allows no attached database, because
  `ATTACH`, even of the same file, would open a handle that can write.
- No write tool is registered, of any kind. There is no "safe" write.
- Every registered tool carries `readOnlyHint=True`, as an honest
  declaration to the host of what the connection already guarantees.

The standardization pipeline, which must write, is a separate command with
its own read-write connection. It never runs inside a tool call, and no tool
can invoke it.

## Consequences

The assistant cannot be made to change data by any prompt, by any text in the
data, or by a bug in a tool's body, because the handle it holds cannot write.
The cost is two connection paths to keep straight, and a pipeline that is a
command rather than something the agent can trigger. That cost is the point:
loading data is a human action with an audit entry, not a conversational one.

## Enforced by

- M1: neither connector protocol declares a method that changes anything, so
  there is nothing for a caller to call;
  `tests/test_connector_contract.py::test_neither_source_can_write`.
- M3: `query/connection.py`;
  `tests/test_query_connection.py::test_a_write_through_the_query_connection_fails`
  and `::test_no_other_file_can_be_opened_for_writing`.
- M5: `mcp/server.py`; `tests/test_mcp_server.py::test_every_registered_tool_is_read_only`
  lists every registered tool and fails if one lacks `readOnlyHint=True`, and
  `::test_a_tool_that_tried_to_write_would_fail` shows the connection refuses a
  write from inside each one.
- M6: the assistant is given this server's tools and no others;
  `tests/test_assistant.py::test_the_session_gets_our_tools_and_nothing_from_the_machine`.
  Its process holds one connection that is not `mode=ro`, which can add to
  `query_log` and do nothing else (ADR-0011).

## Known gaps

`mode=ro` protects the database file. It does not protect the JSON snapshots
on disk, which are inputs to the pipeline rather than anything a tool reads.
