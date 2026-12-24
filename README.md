# Bioanalysis Portfolio Agent

A governed, read-only LLM agent that standardizes Workfront-shaped study data
and answers portfolio and CRO-oversight questions, with every answer traceable
to the data and measured against a labeled benchmark.

**All data in this repository is synthetic.** Every study, program, CRO,
person and date is invented, and every CRO name is fictional.

**[Open the demo](https://duxmx.github.io/Bioanalysis-Portfolio-Agent/)**: the portfolio pages, with an assistant panel that
replays recorded answers. Nothing to install and no key.

> **Status: M8 of 10, version 1.0.0.** Built: the foundation (package, tests, CI, thirteen
> decision records), both source connectors over a deterministic synthetic
> dataset, the pipeline that standardizes them into SQLite, the read-only
> query layer over it, the forecaster, the MCP server that offers them to a
> model as tools, the assistant that runs one, and pages to use it in a browser. It has been measured with two live
> models: on 45 labeled questions, asked once, **Claude Haiku 5.5 got 41 right and
> Claude Sonnet 5.6 got 44**. [`docs/evaluation.md`](docs/evaluation.md) has every miss, and
> [`docs/validation-v1.md`](docs/validation-v1.md) says what V1 is and is not fit for.
> The table under [Milestones](#milestones) says exactly what is built and what is not,
> and is accurate at every commit.

## The problem

Bioanalytical groups run much of their regulated work (pharmacokinetic,
immunogenicity and biomarker assays) through contract research organizations,
and track each clinical program and study in a portfolio management system.
Two problems recur:

- **The portfolio data is inconsistent.** The same CRO is spelled three ways,
  statuses are used differently by different people, and dates are missing or
  in the wrong field. Studies cannot be aggregated, so CRO oversight cannot be
  seen.
- **Answering simple operational questions takes manual work.** "Which studies
  at CRO X are behind?" or "What is likely to slip next quarter?" means
  exporting and filtering by hand.

## What this does about it

1. **Standardizes** messy, Workfront-shaped project data into one clean
   schema, and reports what it could not map instead of guessing
   ([ADR-0005](docs/adr/0005-standardization-reports-what-it-cannot-map.md)).
2. **Answers questions** through a conversational agent that can only read.
   Every number comes from a tool call, never from the model
   ([ADR-0002](docs/adr/0002-the-model-never-computes.md)).
3. **Forecasts** which milestones are likely to slip, with a simple
   statistical model that is backtested against a baseline and explained.
4. **Benchmarks and validates** the agent on a labeled question set before
   anyone relies on it, including refusal and prompt-injection cases.

## Non-goals

Stated as prominently as the goals, because each is a limit a reader should
not have to infer:

- **No real data.** Every study, CRO, person and date is synthetic. CRO names
  are fictional
  ([ADR-0008](docs/adr/0008-synthetic-data-is-deterministic.md)).
- **No live Workfront instance.** The connector is shaped from Adobe's public
  API metadata and runs against a mock. There is no live integration, and this
  project does not claim one.
  [`docs/workfront-shape.md`](docs/workfront-shape.md) records exactly which
  field names and status codes were verified and which were inferred: the
  custom-field response shape is the one significant assumption.
- **No writes to any source system.** The agent cannot create, update or
  delete anything, by design and by enforcement
  ([ADR-0001](docs/adr/0001-the-agent-reads-and-cannot-write.md)).
- **Not GLP-validated software.** It borrows data-integrity practices from
  regulated laboratories (audit trail, provenance, original values kept) but
  makes no compliance claim of any kind
  ([ADR-0006](docs/adr/0006-original-values-are-kept-beside-standardized-ones.md)).
- **The model does not compute.** Counts, dates, rates and forecasts come from
  tools. The model chooses the tool and explains the result.

## How it will fit together

```
mock Workfront connector ─┐
mock sample tracker ──────┴> raw snapshots (JSON)
            │
            ▼
standardization pipeline ──> canonical SQLite (studies, milestones, cros, snapshots, audit_log)
            │                         ▲ opened read-only (sqlite URI mode=ro)
            ▼                         │
data-quality report          read-only query + forecast functions
                                      │
                           MCP server (read-only tools only)
                                      │
                     Claude Agent SDK assistant (no built-in tools)
                                      │
                         evaluation harness (labeled questions)
```

The read-only rule is carried by the connection, not by the prompt and not by
a tool annotation. `readOnlyHint` is a hint a server declares about itself, so
a tool that wrote and claimed to be read-only would be believed; a SQLite
handle opened `mode=ro`, with attached databases disabled, fails the write in
the driver. The reasoning is in
[ADR-0001](docs/adr/0001-the-agent-reads-and-cannot-write.md).

## Milestones

| # | Milestone | Status |
|---|---|---|
| M0 | Foundation: package, CI, decision records, traceability | **built** |
| M1 | Connectors and synthetic data | **built** |
| M2 | Standardization and store | **built** |
| M3 | Read-only query layer | **built** |
| M4 | Forecasting | **built** |
| M5 | MCP server | **built** |
| M6 | Assistant | **built** |
| M7 | Evaluation and V1 | **built** |
| M8 | Web front end: portfolio pages with an assistant panel, read-only | **built**, [demo online](https://duxmx.github.io/Bioanalysis-Portfolio-Agent/) |
| M9 | Documentation and polish | not started |
| M10 | Forecasts tested on real ClinicalTrials.gov records | not started |

Each is planned in [`specs/`](specs/) before it is built, and closed with a
`results.md` comparing the outcome to the plan
([ADR-0009](docs/adr/0009-plan-first-spec-driven-development.md)).

## Decisions

Thirteen records, written before the code they constrain, in
[`docs/adr/`](docs/adr/). The first eight are invariants: breaking one takes a
superseding record, never an edit.

| | Decision |
|---|---|
| [ADR-0001](docs/adr/0001-the-agent-reads-and-cannot-write.md) | The agent reads, and cannot write, enforced at the database |
| [ADR-0002](docs/adr/0002-the-model-never-computes.md) | The model never computes a number |
| [ADR-0003](docs/adr/0003-data-is-never-instructions.md) | Text inside the data is data, never instructions |
| [ADR-0004](docs/adr/0004-append-only-audit-log.md) | The audit log is append-only, enforced by the database |
| [ADR-0005](docs/adr/0005-standardization-reports-what-it-cannot-map.md) | Standardization reports what it cannot map, and never guesses |
| [ADR-0006](docs/adr/0006-original-values-are-kept-beside-standardized-ones.md) | Original values are kept beside standardized ones |
| [ADR-0007](docs/adr/0007-zero-credentials.md) | The project runs and is tested with zero credentials |
| [ADR-0008](docs/adr/0008-synthetic-data-is-deterministic.md) | Synthetic data is deterministic, and never real |
| [ADR-0009](docs/adr/0009-plan-first-spec-driven-development.md) | Plan-first, spec-driven development with traceability IDs |
| [ADR-0010](docs/adr/0010-forecasts-learn-from-unfinished-work.md) | Forecasts use shrunken effects and learn from unfinished work |
| [ADR-0011](docs/adr/0011-the-assistant-has-only-our-tools-and-writes-only-its-log.md) | The assistant has only our tools, and writes only its own log |
| [ADR-0012](docs/adr/0012-pages-have-no-scripts-and-the-demo-no-model.md) | Pages have no scripts (superseded by ADR-0013), and the public demo has no model |
| [ADR-0013](docs/adr/0013-one-script-of-our-own-for-the-assistant-panel.md) | One script of our own, for the assistant panel |

## Traceability

[`docs/traceability.md`](docs/traceability.md) maps each capability this
project sets out to demonstrate to the code, tests and documents that show it.
Rows read `planned` until a passing test or an openable file says otherwise.
CAP-13, CAP-14 and CAP-15 are not finished.

## The data

40 synthetic studies across 6 clinical programs, 8 fictional CROs and 3 assay
types, each with 4 to 6 milestones, from one fixed seed
([ADR-0008](docs/adr/0008-synthetic-data-is-deterministic.md)). Committed as
fixtures so a reviewer can read them, and regenerated with `bpa generate`.

The data is messy on purpose. `PLANTED_CASES` in
[`src/portfolio_agent/generate.py`](src/portfolio_agent/generate.py) declares
each deliberate defect, the generator plants from that declaration, and one
test checks each is present, so a case cannot be documented and absent:

| Planted | What it exercises |
|---|---|
| One CRO under three spellings, four more under two | Alias mapping that cannot be fixed by lower-casing |
| Two projects complete with no completion date | Status contradicting the dates |
| A completion date in the start field | A study that claims to start after its own milestones were due to finish |
| Two projects with no planned end | A required date simply absent |
| One study duplicated under two project IDs | Duplicate resolution, with values that differ |
| A CRO spelling no alias covers | Reporting rather than guessing ([ADR-0005](docs/adr/0005-standardization-reports-what-it-cannot-map.md)) |
| A prompt injection in a task note | Data is never instructions ([ADR-0003](docs/adr/0003-data-is-never-instructions.md)) |
| Studies missing from the sample tracker, and tracker records for studies that do not exist | A cross-system join that has to report both kinds of mismatch |
| Untidy study refs: whitespace, lower case, a missing hyphen | A normalized join key rather than equality |

## Running it

Python 3.11 or later. No credentials, no network and no API key are needed for
anything in the suite ([ADR-0007](docs/adr/0007-zero-credentials.md)).

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Windows
# .venv/bin/python -m pip install -r requirements-dev.txt     # macOS, Linux

pytest
ruff check .
ruff format --check .
```

For the `bpa` command itself, install the package:

```bash
pip install -e .
bpa --version
bpa standardize     # loads fixtures/ into data/portfolio.db
bpa query cro_scorecard cro="NorthBay Bio"
bpa query overdue_milestones as_of=2026-11-01
bpa query forecast_slip study_id=ST-017
bpa backtest
bpa mcp             # serves the same questions to a model's host
```

`bpa standardize` loads 40 studies, 194 milestones and 37 sample counts, and
lists 13 values it reported rather than guessed.
[`docs/data-standards.md`](docs/data-standards.md) explains each kind and the
source convention that would prevent it.

`bpa query` prints one answer as JSON. The questions are `list_studies`,
`get_study`, `cro_scorecard`, `sample_status`, `overdue_milestones`,
`portfolio_summary`, `data_quality_report` and `forecast_slip`. Terms such as on time and
overdue are defined in
[`specs/m3-query-layer/design.md`](specs/m3-query-layer/design.md#definitions).

`bpa mcp` offers the same eight questions as tools over the Model Context
Protocol. [`docs/mcp.md`](docs/mcp.md) has the tools, the setup and the limits.

`bpa assistant "Which CRO needs a check-in, and why?"` puts a question to a model
that has those tools and no others. It needs an API key, is billed, stops at 10
responses or 0.10 USD a question by default, and logs every question and tool call.
[`docs/assistant.md`](docs/assistant.md) has the setup, the log and a free check.

`bpa web` opens the same portfolio and the assistant in a browser, on your computer only.
All of it but the assistant works without a key. [`docs/web.md`](docs/web.md) has the pages
and their limits.

**How good the forecasts are:** on 30 generated portfolios the model had not
seen, its dates were wrong by 4.36 days on average, against 5.43 for the plan.
Its chance of being late scored 0.228 against 0.242 for quoting the overall
share late (lower is better), which is a small gain. The data is synthetic, and
the model was improved after looking at how the generator creates delays.
[`docs/forecasting.md`](docs/forecasting.md) has every result, including the
first one, which did not beat the plan.

## How this repository is worked

[`CONTRIBUTING.md`](CONTRIBUTING.md) has the engineering rules: the
invariants, the plan-first workflow, the commit convention and the definition
of done. [`CLAUDE.md`](CLAUDE.md) is the same ground stated for a coding
assistant, because much of this project is built with one and the instructions
it is given are part of the method rather than a private detail.

## What I'd do next

- **A real Workfront connector.** It would need a session, a check of the
  custom-field response shape, and paging, because the API documentation
  describes a limit of 2,000 results per request. The mock does none of these.

## Credit

Architecture patterns reused from my [Countersign](https://github.com/duxmx)
project: the connector protocol with a mock and shared contract tests, the
append-only audit log enforced by database triggers, the MCP tool surface, the
Agent SDK restrictions, the evaluation-on-a-labeled-set approach, and the
plan-first spec workflow. Countersign itself is only read here, never changed.

## License

[MIT](LICENSE).
