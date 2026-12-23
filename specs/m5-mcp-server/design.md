# M5: MCP server - Design

- **Status:** Agreed
- **Implements:** M5-REQ-01 to M5-REQ-05

## Approach

`src/portfolio_agent/mcp/server.py`, adapted from Countersign's file of the same
name. `build_server(db_path)` checks the store, then registers eight thin
functions, each of which opens a connection, asks one question and closes it.

## Decisions

- **Written out, not generated from the query functions.** The argument
  descriptions are what a model reads, and belong where they can be reviewed. A
  test compares names, arguments and defaults with the query layer, so the two
  cannot drift.
- **A connection per call.** The SDK runs each call on a worker thread, and a
  SQLite connection belongs to the thread that opened it. A store reloaded while
  the server runs is also picked up by the next call.
- **Unknown arguments are refused in a subclass** that extends the SDK's public
  `call_tool` and `list_tools`. The published schema says
  `additionalProperties: false` too, for hosts that check before calling.
- **Dropped from Countersign:** keys, principals, connectors, and the annotations
  for tools that change something. There is no key because every caller gets the
  same read-only answers, and the server is reached only by the program that
  starts it.

## Alternatives considered

| Option | Why not |
|---|---|
| A tool that runs SQL | The model could compute, and would have to learn the schema |
| Set `extra="forbid"` on the SDK's generated argument models | Reaches into its internals |
| HTTP transport | Needs authentication, and nothing here needs it |

## Verification

`test_mcp_server.py` (REQ-01 to 04, through the SDK's own client),
`test_mcp_stdio.py` (REQ-05).
