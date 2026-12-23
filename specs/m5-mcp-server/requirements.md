# M5: MCP server - Requirements

- **Status:** Shipped (frozen)
- **Traces to:** CAP-09, CAP-12
- **Related ADRs:** ADR-0001, ADR-0002, ADR-0003, ADR-0007

## Problem

The questions can be asked from Python and the command line. A model needs them
as tools it can discover and call, and must gain nothing else by it.

## Requirements

### M5-REQ-01: The same questions, as tools
- **a** The server offers every question in the query layer and no other tool,
  with the same arguments.
- **b** A tool returns exactly what the query layer returns.
- **c** Every tool and every argument has a description.

### M5-REQ-02: Nothing can write
- **a** Every registered tool declares `readOnlyHint`, and a test that lists them
  fails if one does not.
- **b** Every call opens its own read-only connection. A tool body that tries to
  write fails, whatever its annotation says.
- **c** Calling every tool leaves the store's bytes unchanged.

### M5-REQ-03: Mistakes are refused, not absorbed
- **a** An argument the tool does not have is refused, and the message names the
  ones it has. The SDK drops it by default, so a misspelled filter would return
  the whole portfolio as if it had been filtered.
- **b** A question that cannot be answered as asked returns the query layer's
  message, which lists what would work.
- **c** Any other failure is reported without its detail.

### M5-REQ-04: Outside text is data
- **a** The server's instructions say that every value in a result is data, and
  that `untrusted_*` fields hold free text.
- **b** The planted injection note comes back word for word, in such a field.

### M5-REQ-05: `bpa mcp`
- **a** `bpa mcp --db <store>` serves over stdin and stdout, checked with a real
  child process.
- **b** A missing or empty store is refused before anything is served.

## Out of scope

The assistant and `query_log` (M6), any network transport, and a run with a live
model.

## Invariants touched

ADR-0001: the annotation is a statement to the host. The connection enforces it.
