# Bioanalysis Portfolio Agent

A governed, read-only LLM agent that standardizes Workfront-shaped study data
and answers portfolio and CRO-oversight questions, with every answer traceable
to the data and measured against a labelled benchmark.

**All data in this repository is synthetic.** Every study, programme, CRO,
person and date is invented, and every CRO name is fictional.

> **Status: M0 of 8.** The foundation is built: package, tests, CI, and the
> nine decision records the rest of the work is held to. None of the data,
> query, forecasting or assistant layers exist yet. The table under
> [Milestones](#milestones) says exactly what is built and what is not, and is
> accurate at every commit.

## The problem

Bioanalytical groups run much of their regulated work (pharmacokinetic,
immunogenicity and biomarker assays) through contract research organizations,
and track each clinical programme and study in a portfolio management system.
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
4. **Benchmarks and validates** the agent on a labelled question set before
   anyone relies on it, including refusal and prompt-injection cases.

## Non-goals

Stated as prominently as the goals, because each is a limit a reader should
not have to infer:

- **No real data.** Every study, CRO, person and date is synthetic. CRO names
  are fictional
  ([ADR-0008](docs/adr/0008-synthetic-data-is-deterministic.md)).
- **No live Workfront instance.** The connector is shaped from Adobe's public
  API documentation and runs against a mock. There is no live integration, and
  this project does not claim one.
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
                         evaluation harness (labelled questions)
```

The read-only rule is carried by the connection, not by the prompt and not by
a tool annotation. `readOnlyHint` is a hint a server declares about itself, so
a tool that wrote and claimed to be read-only would be believed; a SQLite
handle opened `mode=ro` fails the write in the driver. The reasoning is in
[ADR-0001](docs/adr/0001-the-agent-reads-and-cannot-write.md).

## Milestones

| # | Milestone | Status |
|---|---|---|
| M0 | Foundation: package, CI, decision records, traceability | **built** |
| M1 | Connectors and synthetic data | not started |
| M2 | Standardization and store | not started |
| M3 | Read-only query layer | not started |
| M4 | Forecasting | not started |
| M5 | MCP server | not started |
| M6 | Assistant | not started |
| M7 | Evaluation and V1 | not started |
| M8 | Documentation and polish | not started |

Each is planned in [`specs/`](specs/) before it is built, and closed with a
`results.md` comparing the outcome to the plan
([ADR-0009](docs/adr/0009-plan-first-spec-driven-development.md)).

## Decisions

Nine records, written before the code they constrain, in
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

## Traceability

[`docs/traceability.md`](docs/traceability.md) maps each capability this
project sets out to demonstrate to the code, tests and documents that show it.
Rows read `planned` until a passing test or an openable file says otherwise.
Most of them read `planned` today.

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
```

## How this repository is worked

[`CONTRIBUTING.md`](CONTRIBUTING.md) has the engineering rules: the
invariants, the plan-first workflow, the commit convention and the definition
of done. [`CLAUDE.md`](CLAUDE.md) is the same ground stated for a coding
assistant, because much of this project is built with one and the instructions
it is given are part of the method rather than a private detail.

## Credit

Architecture patterns reused from my [Countersign](https://github.com/duxmx)
project: the connector protocol with a mock and shared contract tests, the
append-only audit log enforced by database triggers, the MCP tool surface, the
Agent SDK restrictions, the evaluation-on-a-labelled-set approach, and the
plan-first spec workflow. Countersign itself is only read here, never changed.

## Licence

[MIT](LICENSE).
