# ADR-0002: The model never computes a number

- **Status:** Accepted
- **Date:** 2026-12-23
- **Traces to:** CAP-06, CAP-11, CAP-12

## Context

A language model asked "which CRO has the lowest on-time rate?" will answer.
It will produce a CRO and a percentage, and the percentage will look exactly
like a computed one whether it was counted or guessed. There is no marker in
the output that separates the two, which makes a wrong answer here worse than
no answer: it is indistinguishable from a right one until someone re-derives
it by hand.

Arithmetic over a portfolio is also the part of this problem a database is
good at and a model is not. Counting rows, taking a median, comparing dates
across a time zone boundary: all of it is exact in SQL and approximate in a
transformer.

## Decision

Every number, date, count and rate in an answer comes from a tool result.
The model's job is to choose the tool, pass the right arguments, and explain
what came back.

- Aggregation lives in SQL in the query layer, not in a prompt.
- The forecaster returns its prediction *and its evidence* (sample size, the
  ratio used, the range) so the model can explain the reasoning without
  reconstructing it.
- The system prompt tells the model to answer only from tool results and to
  cite the study IDs or the tool behind each figure.
- When the tools cannot answer, the correct response is "I don't know", not
  an estimate (ADR-0005).

## Consequences

Answers are reproducible: the same question hits the same SQL and returns the
same figure, which is what makes the evaluation set in M7 meaningful at all.
The model cannot answer a question no tool covers, so the tool surface has to
be designed for the questions people actually ask, including decision-shaped
ones ("which CRO needs an oversight check-in?"), not just lookups. That is a
real constraint on design, and a deliberate one.

## Enforced by

- M3: aggregation is SQL in `query/queries.py`, and
  `tests/test_query_oversight.py` works out each figure again without it.
- M6: the system prompt states the rule, and `query_log` keeps every tool call
  behind every answer with its full result, so a figure can be traced to the call
  that produced it;
  `tests/test_assistant.py::test_every_call_is_logged_whether_or_not_it_worked`.
- M7: evaluation scores answers against values computed from the fixtures by code, and
  looks for every number in an answer among the tools' results
  (`evaluation/scoring.py`, `tests/test_evaluation_scoring.py`, `docs/evaluation.md`).

## Known gaps

The model still writes the prose around the numbers, and prose can
misdescribe a correct figure. The query log makes that detectable after the
fact; it does not prevent it.
