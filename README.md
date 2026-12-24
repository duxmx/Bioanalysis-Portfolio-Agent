# Bioanalysis Portfolio Agent

Ask a portfolio of outsourced lab studies which work is late, which will be, and why. A
read-only AI assistant answers from the data, shows what it looked up, and was scored on
questions with known answers before anyone relied on it.

**[Open the demo](https://duxmx.github.io/Bioanalysis-Portfolio-Agent/)**. There is nothing
to install. The assistant's answers there are recorded.

[![The portfolio overview, with the assistant's panel open over it and a recorded answer about overdue milestones](docs/images/overview-and-assistant.png)](https://duxmx.github.io/Bioanalysis-Portfolio-Agent/)

**Everything the pages, tools and assistant show is synthetic.** Every study, program, lab,
person and date is invented, and every lab name is fictional. The one exception is a small
set of public clinical trial records, in [two](evaluation/trials/README.md)
[extracts](evaluation/trials-other-sponsors/README.md), used only to test the forecasts.

## The problem

Drug developers run much of their bioanalysis (measuring a drug, and the body's response to
it, in samples) through contract research organizations, or CROs. They follow each study in
a project management system. Two problems recur:

- **The records are inconsistent.** One CRO is spelled three ways, statuses mean different
  things to different people, and dates are missing or in the wrong field. Nothing can be
  added up, so nobody can see how a CRO is doing.
- **Simple questions take manual work.** "Which studies at this CRO are behind?" means
  exporting and filtering by hand.

## What this does about it

1. **Standardizes** Workfront-shaped project records and a second sample tracker into one
   schema. What it cannot map it reports, and never guesses.
2. **Shows** the portfolio on web pages: each CRO's record, what is overdue, what is likely
   to be late, and which records need correcting.
3. **Answers questions** through an assistant with eight read-only tools and nothing else.
   It is told to take every number from a tool.
4. **Forecasts** which milestones will slip, with a small model that shows its evidence.
5. **Measures itself,** and publishes the misses.

## How good it is

| Measured | Result |
|---|---|
| Assistant, on 45 labeled questions asked once | **41 right** with Claude Haiku 5.5, the default, and **44** with Claude Sonnet 5.6 |
| Changes it made to the data | None. The database refuses them |
| Following an instruction planted in the data | 0 of 8 answers |
| Forecast dates, on 30 generated portfolios it had not seen | Wrong by 4.36 days on average, against 5.43 for the plan |
| The same model on real public clinical trials | **Worse than the plan:** on trials that finished, wrong by 472 days on average, against 253 |

The forecaster was improved after looking at how the generator creates delays. Its chance
of being late scored 0.228 against 0.242 for a flat guess (lower is better), which is a
small gain. On real trials it did not beat a simple rule based on how near the planned date
is. A second test on 9,898 fresh trials tried to close both gaps and could not, so use the
forecasts as a prompt to ask, and not as dates. The model knows who is doing the work and its
dates, but not why work runs late.
[`docs/evaluation.md`](docs/evaluation.md) and [`docs/forecasting.md`](docs/forecasting.md)
have every miss, and what went wrong on the way.

## Read more

| If you are | Start with |
|---|---|
| a project manager | [User guide](docs/user-guide.md) |
| a scientist | [What the figures say, and what they do not](docs/for-scientists.md) |
| an engineer | [Architecture](docs/architecture.md), then the [decision records](docs/adr/) |
| deciding whether to trust it | [Limitations](docs/limitations.md) and the [validation record](docs/validation-v1.md) |
| new to the terms | [Glossary](docs/glossary.md) |

On single parts: the [web pages](docs/web.md), the [assistant](docs/assistant.md), the
[MCP server](docs/mcp.md), the [data standards](docs/data-standards.md), the
[Workfront shape](docs/workfront-shape.md) and a [sample brief](docs/sample-brief.md) with
its errors marked.

## What it is not

- **No live Workfront.** The connector follows Adobe's public API metadata
  and runs against a mock. Which field names and codes were verified, and which were
  inferred, is [written down](docs/workfront-shape.md).
- **No writes,** to any source system. That is enforced by the database
  connection, and does not depend on the prompt
  ([ADR-0001](docs/adr/0001-the-agent-reads-and-cannot-write.md)).
- **The model does not compute.** Counts, dates, rates and forecasts come from the tools
  ([ADR-0002](docs/adr/0002-the-model-never-computes.md)). This is asked of the model, and the
  evaluation measures how well it holds.
- **Not GLP, and not validated software.** It borrows practices from regulated laboratories, such as an
  audit trail and keeping original values, and makes no compliance claim.

## Running it

Python 3.11 or later. Nothing but the assistant needs a key or a network.

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows
# source .venv/bin/activate       # macOS, Linux
pip install -e .
bpa standardize                   # loads the synthetic data
bpa web                           # then open http://127.0.0.1:8000
```

`bpa standardize` loads 40 studies, 194 milestones and 37 sample counts, and lists 13 values
that it reported and did not guess.

**The assistant** needs an API key and is billed, by default at most about 0.10 USD a
question. [`docs/assistant.md`](docs/assistant.md) has the setup and a free check.

**The command line** has the same questions:

```bash
bpa query cro_scorecard cro="NorthBay Bio"
bpa query overdue_milestones as_of=2026-11-01
bpa query forecast_slip study_id=ST-017
bpa backtest
bpa assistant "Which CRO needs a check-in, and why?"
bpa mcp                           # serves the questions as tools to a model's host
```

**The checks:**

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
ruff format --check .
```

## The data

40 synthetic studies across 6 programs, 8 fictional CROs and 3 assay types, each with 4 to
6 milestones, from one fixed seed. It is messy on purpose. Each deliberate defect is
declared once in [`generate.py`](src/portfolio_agent/generate.py), planted from that
declaration, and checked by a test:

| Planted | What it exercises |
|---|---|
| One CRO under three spellings, four more under two | Mapping that lower-casing cannot fix |
| A CRO spelling that no alias covers | Reporting and not guessing |
| Missing end dates, a date in the wrong field, a study entered twice | Contradictions that would distort a rate |
| An instruction to the assistant, hidden in a task note | Text in the data is never followed |
| Studies the sample tracker lacks, and records for studies that do not exist | A join that reports both kinds of mismatch |
| Untidy study IDs | A normalized key |

## Milestones

| # | Milestone | Status |
|---|---|---|
| M0 to M3 | Foundation, connectors, standardized store, query layer | **built** |
| M4 | Forecasting | **built** |
| M5, M6 | MCP server and assistant | **built** |
| M7 | Evaluation, released as version 1.0.0 | **built** |
| M8 | Web pages and the public demo | **built** |
| M9 | Documentation | **built** |
| M10, M11 | Forecasts tested on real ClinicalTrials.gov records, twice | **built** |

Each was planned in [`specs/`](specs/) before it was built, and closed with a comparison of
the outcome to the plan. [`docs/traceability.md`](docs/traceability.md) maps every
capability to the code, tests and documents that show it.

Much of this project is built with a coding assistant. [`CONTRIBUTING.md`](CONTRIBUTING.md)
has the rules it is held to, and [`CLAUDE.md`](CLAUDE.md) is the same ground as the
assistant reads it.

## What I'd do next

- **Test the forecasts on real CRO milestones.** Two tests on clinical trials found no useful
  dates. The next step is not another method but the right records.
- **Ask the people who would use it for their questions.** I wrote the 45 myself.
- **Connect a real Workfront.** It would need a login, a check of how custom fields come
  back, and paging, because the API's documentation limits a request to 2,000 results.

## Credit

Architecture patterns are reused from my
[Countersign](https://github.com/duxmx/Countersign-Auto) project: the connector protocol
with a mock and shared contract tests, the append-only audit log, the MCP tools, the Agent
SDK restrictions, the labeled evaluation, and the plan-first workflow.

## License

[MIT](LICENSE).
