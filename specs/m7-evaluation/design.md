# M7: Evaluation and V1 - Design

- **Status:** Agreed
- **Implements:** M7-REQ-01 to M7-REQ-05

## Approach

```
evaluation/
  README.md            the rules, written before any run
  questions.json       the test set, written by code
  development.json     the development set, written by code
  runs/                one file for each set and model
src/portfolio_agent/evaluation/
  gold.py              answers worked out from the rows in plain Python
  questions.py         the questions, and how the tools answer each
  scoring.py           right or wrong, and numbers no tool returned
  run.py               asks, records, and reports
scripts/
  build_evaluation.py  rewrites the two sets
  evaluate_assistant.py  the live run
```

The report and the separate held-out set follow Countersign's
`extraction/evaluation.py`. The scoring is new, because these answers are prose.

## Order of work

1. The questions, answers and rules are committed.
2. The harness is built and checked with a scripted model.
3. **Stop. A person approves the first billed question.**
4. Development set. The prompt or limits may change, only because of what it shows.
5. The prompt and limits are frozen in a commit.
6. The test set, once on each model. Nothing changes after it.

## Decisions

- **Each question that has a definite answer asks for a last line, `ANSWER: ...`,** in
  a stated form. It is compared exactly. The request is part of the question, not of
  the assistant's prompt, so the prompt that is measured is the one that ships.
- **Every such question allows `UNKNOWN`,** so the form does not hint which ones have no
  answer.
- **Dates must match exactly.** The plan was a tolerance. The tools return the date, so a
  tolerance would only excuse a date that no tool gave.
- **The development set is a different portfolio** (seed 9000, one that forecasting
  already used for development). Sharing the data would share the answers and the one
  planted note.
- **Refusals are scored by fixed phrases,** and a person then reads all of them.
  Disagreements are reported and the score is not changed.
- **Forecast answers come from the forecaster itself.** These questions measure whether
  the assistant reports a forecast faithfully. Whether forecasts are any good is
  `docs/forecasting.md`.

## Alternatives considered

| Option | Why not |
|---|---|
| A model as judge | Billed, not repeatable, and one more thing to validate |
| Structured output for every answer | Would measure a different assistant from the one that ships |
| Matching anywhere in the prose | A list of every study would contain every right answer |
| One run, on the default model | Says nothing about whether a larger model is worth its price |
