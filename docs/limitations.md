# Limitations

What this project does not do, and where its results stop. Each point links to the
evidence.

## The data

- **Everything you see is synthetic.** One program wrote it, with problems planted on purpose. Real
  records would be messy in ways nobody planned
  ([ADR-0008](adr/0008-synthetic-data-is-deterministic.md)).
- **It is small.** 40 studies, 8 CROs and one date. A rate can rest on a handful of
  milestones, which is why the pages show the counts beside it.
- **There is no live connection to anything.** Both sources are stand-ins. The shape of the
  Workfront records follows public documentation, and parts of it are inferred
  ([`workfront-shape.md`](workfront-shape.md)).
- **There is no history of plans.** If a planned date was moved, only the last one is known.
  A CRO that keeps moving its dates would look punctual.
- **It says nothing about the science.** There are no measurements, failed runs or repeat
  analyses here, only dates and sample counts.

## The assistant

- **It makes mistakes.** On 45 questions asked once, the default model got 41 right and the
  larger one 44 ([`evaluation.md`](evaluation.md)).
- **The default model strays.** It answered two of three questions that had nothing to do
  with the portfolio, though it is told not to.
- **A right answer can leave out what matters.** A sample brief had no wrong figure and
  five other faults ([`sample-brief.md`](sample-brief.md)).
- **Its numbers are checked only in the evaluation.** It is told to use only what the tools
  return. Nothing stops it from doing otherwise in daily use.
- **The test was small, and written by the author of the tools.** Nobody else's questions
  have been tried, and no independent person has read the answers.
- **Resisting planted instructions was tested on one note.** None of 8 answers followed it.
  Someone who tried hard might do better. What cannot happen is a change to the data,
  because the connection does not allow one
  ([ADR-0001](adr/0001-the-agent-reads-and-cannot-write.md)).

## The forecasts

- **Their dates did not hold up on real records.** On generated data, from a generator with
  the same shape as the model, they beat the plan by about one day in five and a half. On
  public clinical trials that finished, they were wrong by 472 days on average, against 253
  for the plan ([`forecasting.md`](forecasting.md#real-trials)). Most trials missed the plan's
  date too, so neither is one to promise. A second test, on fresh trials, found that the model
  did no better than never giving a date
  ([results](forecasting.md#a-second-test-on-fresh-trials)).
- **They have not been tested on real bioanalytical milestones.** A trial is longer, and ends
  for other reasons.
- **The chance of being late is a reason to ask, not to act.** On generated portfolios it is a
  little better than a flat guess, and ranks late work better than sorting by the planned
  date. On two sets of real trials it did not beat that sorting.
- **Forecasts for work that has not started are untested.**

## The pages

- **One person at a time, on their own computer.** There are no accounts, so they are not
  for a network.
- **The public demo is a recording.** Its answers were given on 2026-12-24, and it takes no
  new questions.
- **They were checked by hand in one browser.** Nobody has tried them with a screen
  reader ([`web.md`](web.md)).

## What it is not

It is not validated software, makes no compliance claim, and is not for real studies.
[`validation-v1.md`](validation-v1.md) says what was shown and what was not.
