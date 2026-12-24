# Architecture

For engineers. What the parts are, how a question travels through them, where each
guarantee is enforced, and how to extend it. Reasons are in the
[decision records](adr/).

## The parts

```mermaid
flowchart TD
    P[Portfolio source, Workfront-shaped mock] --> S[standardize]
    T[Sample tracker, mock] --> S
    S -->|writes| DB[(SQLite store)]
    DB -->|read-only connection| Q[query: eight questions, with forecasts]
    Q --> C[bpa query]
    Q --> M[MCP server: eight tools]
    Q --> W[web pages]
    M --> A[assistant: Agent SDK session]
    A --> W
    A -->|append only| L[(query log)]
    A --> E[evaluation]
```

| Package | Does | Builds on |
|---|---|---|
| `connectors/` | Two read-only protocols, their record types and mocks | the committed fixtures |
| `standardize/` | Raw records in, standard rows and `quality_issues` out | connectors, `db/` |
| `db/` | Migrations, the writing connection, the audit log and the query log | nothing else here |
| `query/` | The eight questions in hand-written SQL, on a read-only connection | `db/` for the schema version, `standardize/` for tidying IDs and names, `forecast/` |
| `forecast/` | The model and its backtest | the rows it is given; the backtest also generates and loads portfolios |
| `mcp/` | The eight questions as tools | `query/` |
| `assistant.py` | One question to a model: options, hooks, limits, log | `mcp/` by name, `db/` for the log |
| `web/` | The pages, the chat and the demo | `query/`, `assistant.py`, and `evaluation/` for the demo |
| `evaluation/` | Labeled questions, scoring, and the runner | `assistant.py`, `query/` |
| `generate.py` | The synthetic data, from one seed | nothing else here |

The query log is a table in the same store. It is written through a connection of its own
that can add an entry and do nothing else.

## Loading data

`bpa standardize` reads both sources, and in one transaction writes:

1. every record exactly as it arrived (`source_records`);
2. the standard rows (`studies`, `milestones`, `sample_counts`), where a value that could
   not be mapped is `NULL`;
3. a row in `quality_issues` for each of those, and for each contradiction;
4. an entry for each source in `audit_log`.

Vocabularies are mapped by exact match against tables kept by hand in
[`reference.py`](../src/portfolio_agent/standardize/reference.py). Nothing is matched by
similarity (ADR-0005).

Each load is a new snapshot, and nothing overwrites an old one. Questions read the
newest.

## The path of a question

1. The page posts it with a token that only our own pages have. `web/chat.py` takes one
   question at a time, and only while the spending limit allows it.
2. `assistant.py` first opens a session that never reaches the model, to see that it has
   exactly the eight tools. If not, nothing is asked.
3. The model picks tools. A hook refuses any other tool before it runs.
4. Each tool opens its own read-only connection, asks one question and closes it. A wrong
   argument or an unknown name is refused with the values that would work.
5. The answer, how it ended, the cost, and every call with its full result go into the
   query log, whether or not it worked.
6. The browser is sent to a page that reads the answer back from the log. A reload does
   not ask again.

## Where each guarantee is enforced

| Guarantee | Enforced by | Shown by |
|---|---|---|
| The agent cannot write | SQLite's `mode=ro`, with attached databases switched off, in `query/connection.py` | `test_a_write_through_the_query_connection_fails`, `test_a_tool_that_tried_to_write_would_fail` |
| Logs cannot be edited | Triggers in the database | `test_an_entry_cannot_be_changed_or_removed`, `test_the_log_connection_can_do_nothing_but_append` |
| No other tool is used | A hook, and a check before each question | `test_any_other_tool_is_refused_before_it_runs`, `test_nothing_is_asked_when_the_tools_are_wrong` |
| Nothing is guessed | Exact lookup, with a report for the rest | `tests/test_standardize_pipeline.py` |
| Text from the data cannot become markup or a script | Escaping, and a policy that allows one script | `test_markup_in_the_data_stays_text`, `test_every_response_refuses_any_script_but_ours` |
| The suite needs no key and no network | A scripted model in the tests | `test_ci_defines_no_secrets` |

**These are asked of the model and not enforced:** using only the tools' numbers, staying on
the subject, and not following instructions in the data. They are in the prompt, and
[`evaluation.md`](evaluation.md) measures how often they hold.

## Choices worth knowing

- **SQLite, one file.** One person and a few hundred rows. A server would add an
  account to manage and no benefit.
- **SQL by hand.** The eight questions are the product, and a reviewer can read them.
- **Pages rendered on the server, with one small script.** There is no build step. The
  demo uses the same templates, written to files.
- **The model is small and explainable.** Three factors and their counts can be shown
  beside every forecast.

## Extending it

- **A new spelling of a CRO:** add it in `reference.py`, and load again. It is a reviewed
  change on purpose.
- **A new question:** write the function in `query/`, with its result type, and add it to
  `QUERIES`. Then add the tool in `mcp/server.py`, where a test fails until the two lists
  agree. Aggregate in SQL, never in the prompt (ADR-0002).
- **A real source:** implement the protocol in `connectors/base.py`, and add it to the
  contract tests in `tests/test_connector_contract.py`.
  [`workfront-shape.md`](workfront-shape.md) lists what to check first.
- **Another prompt or model:** try it on the development set. The 45 test questions
  have been seen, so a change that they prompted needs new ones
  ([`validation-v1.md`](validation-v1.md#when-to-do-this-again)).

Setup, conventions and the definition of done are in
[`CONTRIBUTING.md`](../CONTRIBUTING.md).
