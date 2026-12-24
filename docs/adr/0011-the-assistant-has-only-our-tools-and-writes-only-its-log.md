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
settings, skills, plugins or other servers are loaded. The session runs in empty
temporary folders.

The SDK's options are not relied on alone, for the reason under *Finding* below:

- A hook refuses every tool that is not one of the eight, by exact name, before it
  runs. If the hook itself breaks, the call is blocked.
- Before each question, a session that never reaches the model is opened to read the
  list of tools. Unless it is exactly the eight, the question is not asked.
- The session that answers is checked again, and ended if its list is wrong.

**What a question may cost.** Every question has a turn limit, a cost limit, a time
limit and a limit on the length of one response.

**Who writes the log.** The assistant's process, not the model and not the MCP
server. Its connection carries a SQLite authorizer that allows one thing beyond
reading `query_log`: inserting into it. Any other statement is refused by the
database, including a write to a study.

A billed run starts only when `ANTHROPIC_API_KEY` is set. A login found on the
machine is not used.

## Finding: browser tools that no option covered

An earlier draft of this record said that anything not allowed is denied. That was
wrong, and review of M6 found it. With `CLAUDE_CODE_REMOTE=true` and
`CLAUDE_CODE_ENABLE_CFC=1` in the environment, SDK 0.2.204 gave the model 20
`mcp__claude-in-chrome__*` tools, which control the user's browser. `tools: []`,
`strict_mcp_config` and `permission_mode: "dontAsk"` did not stop them, and a
scripted call to one was answered.

Repeating it here also needed a login in the environment that may use the browser
tools; without one the SDK leaves them out. A made-up token was enough. Starting
them also rewrote the user's own browser registration to point at the session's
temporary folder.

They are now switched off in three ways, each of which removed them by itself in the
review: the `no-chrome` flag, `mcp__claude-in-chrome` among the disallowed tools, and
emptying every inherited variable whose name starts with `CLAUDE`.

The dry check had missed it by asking whether the eight tools were *among* those
offered. It now requires exactly the eight, and allows by name one placeholder that
the SDK adds, `DeferredToolPlaceholder`, which does nothing.

## Consequences

- The model still cannot write anything. It can only call tools, and their
  connections are read-only as before.
- One process now holds a connection that can add a row to one table. That is a
  weaker statement than ADR-0001 made, and the price of a log in the same file as
  the data it describes.
- The question, the answer and full tool results are stored. With real data the
  log would need the same protection as the portfolio.

- Opening a session to check the tools adds a few seconds to each question. It costs
  nothing.

## Enforced by

- `assistant.py` and `db/query_log.py`; `tests/test_assistant.py`, and
  `tests/test_db_query_log.py::test_the_log_connection_can_do_nothing_but_append`.
- `scripts/assistant_dry_check.py`, run by hand, checks the same with the real SDK
  against a scripted API, with and without the variables above.

## Known gaps

- The hook and the check are the SDK's to honor. A tool that the SDK ran without
  calling the hook, and left out of its list, would not be caught.
- The cost limit is checked between responses, on the SDK's own estimate, so a
  question can pass it by the cost of one response.
- A process killed outright writes no entry for the question it was working on.
