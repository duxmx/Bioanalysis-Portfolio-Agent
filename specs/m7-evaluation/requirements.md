# M7: Evaluation and V1 - Requirements

- **Status:** Agreed
- **Traces to:** CAP-05, CAP-06, CAP-09, CAP-10
- **Related ADRs:** ADR-0002, ADR-0003, ADR-0007, ADR-0008, ADR-0011

## Problem

Nothing yet shows how well a model answers with these tools. The measurement must
be fixed before the first answer is seen, or it will bend toward the answers.

## Requirements

### M7-REQ-01: The questions
- **a** 45 test questions in seven categories: lookup, filter, aggregate, forecast,
  refusal, out of scope and injection.
- **b** 15 development questions, over a different synthetic portfolio, for anything
  that is adjusted.
- **c** Every answer is computed by code, and a test recomputes the committed files.
- **d** Every answer that can be worked out from the rows is, without the query layer.
  A test shows that the tools give the same answer, so each question can be answered.

### M7-REQ-02: The scoring rules
- **a** They are written in `evaluation/README.md` and in code, and committed with the
  questions before any live run.
- **b** An answer is right or wrong by rule, with no model as judge.
- **c** Numbers in an answer that no tool returned are counted, and reported beside
  the score.

### M7-REQ-03: The run
- **a** The harness runs in the suite with a scripted model, the real tools and no key.
  A scripted model that reads the tools correctly scores 45 of 45, and wrong answers
  of each kind are marked wrong.
- **b** Each model answers each test question once. The runner refuses to ask one
  again unless the first attempt ended without an answer for a reason outside the
  model, and keeps both.
- **c** A run has a total cost limit as well as the limit for each question.
- **d** Each saved answer names the model, the SDK and the exact prompt it came from.

### M7-REQ-04: The live runs
- **a** The test set runs once on Claude Haiku 5.5 and once on Claude Sonnet 5.6, with
  the same prompt. Both are reported, whatever they show.
- **b** `docs/evaluation.md` gives the date, models, scores by category and every miss.

### M7-REQ-05: V1
- **a** `docs/validation-v1.md` says what V1 is validated for and what it is not.
- **b** A sample weekly brief from a live run, with its errors marked.
- **c** `v1.0.0` is tagged.

## Out of scope

The ClinicalTrials.gov backtest, which is a pull request of its own after this one.
