# The MCP server

`bpa mcp` offers the query layer to a language model as eight tools, over the
Model Context Protocol. A host such as Claude Code starts it and talks to it
through stdin and stdout.

**What is tested:** every tool through the SDK's own client, and the command in a
real child process. Two live models have used the tools through this project's own
assistant ([`evaluation.md`](evaluation.md)). **What is not:** the host setup below
follows the host's documentation and is not run by the project's checks.

## The tools

| Tool | Answers |
|---|---|
| `list_studies` | Which studies match a program, phase, CRO, assay type or status? |
| `get_study` | What is in this study, and what in it could not be mapped? |
| `cro_scorecard` | How is this CRO doing? |
| `sample_status` | How many samples are expected, received and analyzed? |
| `overdue_milestones` | What is late now, or was on an earlier date? |
| `portfolio_summary` | How do programs, CROs or assay types compare? |
| `data_quality_report` | What could not be mapped in the source data? |
| `forecast_slip` | What is likely to finish late, and why? |

There is no tool that loads data, runs SQL or changes anything.

## Why nothing can be written

1. **The connection.** Each call opens the store with SQLite's `mode=ro`, so a
   write fails in the database. This is the part that counts
   ([ADR-0001](adr/0001-the-agent-reads-and-cannot-write.md)).
2. **The tools.** None of them writes, and a test compares the list with the
   query layer.
3. **The annotation.** Each declares `readOnlyHint`. That is a statement to the
   host and prevents nothing by itself.

`test_a_tool_that_tried_to_write_would_fail` replaces each tool's question with
one that writes, and shows that the database refuses it.

## Mistakes a model can make

- **A misspelled argument is refused.** The SDK ignores an argument it does not
  know. Asked for `cro_name="NorthBay Bio"`, it returned all 40 studies as if
  they were that CRO's. This server names the arguments the tool accepts instead.
- **An unknown CRO, study or status is refused,** with the valid values. It is
  never matched to the nearest one.
- **Filters that contradict each other are refused,** such as a study with a CRO
  that does not run it, and so is a date the data does not cover. An empty result
  would read as "nothing is wrong there".
- **Any other failure** is reported without its detail, which goes to stderr.

## Text inside the data

Notes, study names and original values come from people outside this system. They
are returned in fields named `untrusted_*`, and the server's instructions tell
the model to report such text and not follow it
([ADR-0003](adr/0003-data-is-never-instructions.md)).

A few short values are stored as the source sent them without that prefix: the
program ID, therapeutic area, tracking state and source IDs. The instructions
therefore say that everything in a result is data, and not only the marked
fields. Whether a model follows them is measured in M7. A model that does not
still cannot change anything.

## Running it

```bash
pip install -e .
bpa standardize     # creates data/portfolio.db
bpa mcp             # serves it, and waits for a host
```

To connect Claude Code, give full paths, because the host chooses the folder the
server starts in:

```bash
claude mcp add bioanalysis-portfolio -- /full/path/to/bpa mcp --db /full/path/to/portfolio.db
```

No key is needed. The host's model is billed by whoever runs the host, and the
answers it reads are sent to that model's provider. The data here is synthetic.

## Limits

- **Calls from another host are not recorded.** The query log covers questions asked
  through [`bpa assistant`](assistant.md).
- **`forecast_slip` shows the 10 highest risks** unless asked for more, up to 50.
  Its counts cover everything that matches, and `more` says when the list was cut.
