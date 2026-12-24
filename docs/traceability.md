# Traceability

The capabilities this project sets out to demonstrate, each with a permanent
ID, and the evidence in the repository for each: code, tests, documents and
recorded live runs.

The chain a reviewer can follow:

```
CAP-nn (capability)
  -> M<n>-REQ-<nn>   requirement, specs/m<n>-*/requirements.md
    -> ADR-<nnnn>    decision, docs/adr/
      -> M<n>-T<nn>  task, specs/m<n>-*/tasks.md
        -> commit    "Refs: M<n>-REQ-<nn>, M<n>-T<nn>"
          -> test    docstring "Covers: M<n>-REQ-<nn>"
            -> PR    and specs/m<n>-*/results.md
```

## Rules

- IDs are permanent. Never renumbered, never reused.
- A status changes only with evidence: a passing test or a file a reviewer can
  open, named in the Evidence column. `planned` and `partial` are honest
  states.
- Nothing in the README or the docs claims what the code does not do.

## Capabilities

| ID | Capability |
|---|---|
| CAP-01 | Standardize inconsistent portfolio project data into one schema |
| CAP-02 | Aggregate clinical program and study information |
| CAP-03 | Give visibility into CRO oversight efficiency |
| CAP-04 | Forecast milestone slip, with the model explained and backtested |
| CAP-05 | Develop, benchmark and validate a V1 against a labeled set |
| CAP-06 | Answer portfolio questions through a conversational assistant |
| CAP-07 | Interface with more than one source system, joined on a standard key |
| CAP-08 | Govern the data: audit trail, provenance, data integrity practices |
| CAP-09 | Enforce read-only guardrails against prompt injection and writes |
| CAP-10 | Support operational decisions, not just lookups |
| CAP-11 | Query a relational database with hand-written SQL |
| CAP-12 | Integrate an LLM with tools through a conversational AI framework |
| CAP-13 | Communicate to scientists, project managers and engineers |
| CAP-14 | Model biopharma drug development and clinical study structure |
| CAP-15 | Run the project itself to a documented engineering process |

## Evidence matrix

| ID | Status | Evidence | Milestone |
|---|---|---|---|
| CAP-01 | done | `standardize/`, `quality_issues`, `docs/data-standards.md`, `tests/test_standardize_mapping.py`, `tests/test_standardize_pipeline.py` | M2 |
| CAP-02 | done | `portfolio_summary` by program, CRO or assay type, `list_studies`, `get_study`; `tests/test_query_studies.py`, `tests/test_query_oversight.py` | M1, M3 |
| CAP-03 | done | `cro_scorecard`, `overdue_milestones`, `sample_status`; `tests/test_query_oversight.py`; the overview and CRO pages of `bpa web`, `tests/test_web.py` | M3, M8 |
| CAP-04 | done | `forecast_slip`, `bpa backtest` against the plan, `docs/forecasting.md`, ADR-0010; `tests/test_forecast_model.py`, `tests/test_forecast_slip.py`, `tests/test_forecast_backtest.py`. Tested on real trials by `scripts/backtest_trials.py`, where its dates were worse than the plan's on trials that finished; `tests/test_forecast_trials.py`, ADR-0014. A second test (`scripts/backtest_fresh_trials.py`, `tests/test_forecast_fresh_trials.py`, ADR-0015) did not close that gap | M4, M10, M11 |
| CAP-05 | done | 45 labeled questions and a separate development set, with rules fixed before any run (`evaluation/README.md`), a harness checked with a scripted model, and one test run on each of two live models with scores by category and every miss (`docs/evaluation.md`, `evaluation/runs/`); `tests/test_evaluation_scoring.py`, `tests/test_evaluation_run.py`. `docs/validation-v1.md` says what V1 is and is not validated for. | M7 |
| CAP-06 | done | `bpa assistant` with follow-ups, `docs/assistant.md`, ADR-0011; `tests/test_assistant.py`, `scripts/assistant_dry_check.py`. Two live models answered 41 and 44 of 45 labeled questions (`docs/evaluation.md`). In a browser with `bpa web`, `docs/web.md`. | M6, M7, M8 |
| CAP-07 | done | `PortfolioSource` and `SampleTracker` protocols, both mocks, `tests/test_connector_contract.py`; joined on a normalized study ID in `tests/test_standardize_pipeline.py::test_untidy_refs_join_and_mismatches_are_reported`. Both sources are mocks. | M1, M2 |
| CAP-08 | done | ADR-0004, ADR-0006, `source_records`, and `audit_log` and `query_log` with their triggers; `tests/test_db_audit.py`, `tests/test_db_query_log.py` | M2, M6 |
| CAP-09 | done | ADR-0001, ADR-0003; read-only connector protocols, the planted injection note, and a connection that cannot write (`tests/test_query_connection.py`), including from inside every tool (`tests/test_mcp_server.py`). Live, both models refused all 5 requests for a change, and none of the 8 answers on the planted note followed it (`docs/evaluation.md`). | M1, M3, M5, M7 |
| CAP-10 | done | `cro_scorecard` and `forecast_slip` return their evidence, and `bpa assistant --brief` asks for a weekly oversight brief. A brief from a live run is in `docs/sample-brief.md`, with its errors marked. | M3, M4, M6, M7 |
| CAP-11 | done | hand-written SQL in `query/queries.py`, checked against an independent calculation in `tests/test_query_oversight.py` | M3 |
| CAP-12 | done | MCP server, `bpa mcp`, `docs/mcp.md`, and the Agent SDK session in `assistant.py`; `tests/test_mcp_server.py`, `tests/test_mcp_stdio.py`, `tests/test_assistant.py` | M5, M6 |
| CAP-13 | done | `docs/user-guide.md` for project managers, `docs/for-scientists.md`, `docs/architecture.md` for engineers, and the write-ups of the live runs (`docs/evaluation.md`, `docs/sample-brief.md`). Links and commands in them are checked by `tests/test_documents.py`. None has been tried on such a reader. | M7, M9 |
| CAP-14 | done | program, phase, assay type and milestone kind in `generate.py`, the fixtures and the store; `docs/glossary.md`, which `tests/test_documents.py` compares with the code | M1, M2, M9 |
| CAP-15 | done | ADR-0009, a plan pushed before the work and results after it for every milestone in `specs/`, `CONTRIBUTING.md`, `CLAUDE.md`, `tests/test_project.py`, CI on every push | M0 to M11 |

## Decisions

| ID | Decision | Status | Enforced from |
|---|---|---|---|
| ADR-0001 | The agent reads, and cannot write, enforced at the database | Accepted | M3, M5, M6 (enforced); one sentence superseded by ADR-0011 |
| ADR-0002 | The model never computes a number | Accepted | M3 (enforced), M6 (prompt, log), M7 (measured) |
| ADR-0003 | Text inside the data is data, never instructions | Accepted | M1 (fixture), M5 (instructions), M6 (prompt), M7 (measured) |
| ADR-0004 | The audit log is append-only, enforced by the database | Accepted | M2, M6 (enforced) |
| ADR-0005 | Standardization reports what it cannot map, and never guesses | Accepted | M2 (enforced) |
| ADR-0006 | Original values are kept beside standardized ones | Accepted | M2 (enforced) |
| ADR-0007 | The project runs and is tested with zero credentials | Accepted | M0 |
| ADR-0008 | Synthetic data is deterministic, and never real | Accepted | M1 (enforced); one exception in ADR-0014 |
| ADR-0009 | Plan-first, spec-driven development with traceability IDs | Accepted | M0 |
| ADR-0010 | Forecasts use shrunken effects and learn from unfinished work | Accepted | M4 (enforced) |
| ADR-0011 | The assistant has only our tools, and writes only its own log | Accepted | M6 (enforced) |
| ADR-0012 | Pages have no scripts, and the public demo has no model | Accepted | M8 (enforced); the ban on scripts superseded by ADR-0013 |
| ADR-0013 | One script of our own, for the assistant panel | Accepted | M8 (enforced) |
| ADR-0014 | Public trial records are used for one backtest, and nowhere else | Accepted | M10 (enforced); one extract became two in ADR-0015 |
| ADR-0015 | A second set of public trials is used for one more test | Accepted | M11 (enforced) |
