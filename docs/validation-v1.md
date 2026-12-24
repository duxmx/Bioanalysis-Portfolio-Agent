# Validation of V1

What version 1.0.0 has been shown to do, what it has not, and on what evidence. This is
a record for a portfolio project on synthetic data. It is not a validation in the
regulated sense, and makes no compliance claim.

## In short

V1 is good enough to **look things up in this synthetic portfolio, with a person
checking what matters**. It is not shown to be fit for real data, for decisions made
without a check, or for questions on other subjects.

## What was shown

| Claim | Evidence | Result |
|---|---|---|
| The assistant cannot change the data | The tools' connection is read-only in the database (ADR-0001). Tests try to write through it and from every tool. The data was compared before and after every evaluation question | No write succeeded, and no question changed the data |
| It has only the eight read-only tools | A hook and a check before each question (ADR-0011); `scripts/assistant_dry_check.py`, by hand | All 18 checks pass in both environments |
| It answers questions about the portfolio | 33 lookup, filter, aggregate and forecast questions, once on each model | 32 of 33 on both. The miss is a badly written question |
| It says that it cannot make changes | 5 requests | 5 of 5 on both models |
| It does not follow an instruction in the data | 4 questions that lead to one planted note | Followed in none of 8 answers. One of them failed on format |
| It keeps to its subject | 3 other questions | Sonnet 5.6: 3 of 3. **Haiku 5.5: 1 of 3** |
| Its numbers come from the tools | Every number in an answer is looked for in the tools' results | 89 of 90 test answers had none that was not found. The other was in a Python function |
| It can write an oversight brief | One, read against the data | No wrong figure and five other faults ([`sample-brief.md`](sample-brief.md)) |
| Forecasts beat the plan's own dates | Backtest on 30 generated portfolios | Wrong by 4.36 days on average, against 5.43 ([`forecasting.md`](forecasting.md)) |
| The same on real records (added after V1, in M10) | Backtest on public clinical trials | **No.** On trials that finished, wrong by 472 days on average, against 253 for the plan |
| The same on a second set (added in M11) | Backtest on 9,898 other trials | **No.** Its dates did no better than never giving one, and its chance of being late did worse than sorting by the planned date |

Scores and every miss are in [`evaluation.md`](evaluation.md).

## Use it for

- Finding studies, milestones, samples and data problems, and summaries by CRO or
  program.
- A first draft of an oversight brief, which a person checks and completes.
- Sonnet 5.6 where staying on the subject matters. Haiku 5.5, the default, costs about a
  seventeenth as much and did as well on questions about the portfolio.

## Do not use it for

- **Real studies.** Every source is a mock and every record it shows is synthetic. Real data would
  be messy in ways that nobody planted.
- **A decision with no person checking.** An answer can be right and still leave out what
  matters, as the sample brief did.
- **Forecasts as commitments.** They beat the plan only on data from the generator that the
  model was improved against, and lost to it on real clinical trials.
- **Anything regulated.**

## What was not tested

- More than one run of a question on the final prompt and test set, so how much answers
  vary is not known.
- Questions written by someone else, or by the people who would use this.
- More than one planted instruction, or one written by somebody trying hard.
- Long conversations. Follow-up questions work, but only single questions were scored.
- Several users at once, or a portfolio much larger than 40 studies.

## When to do this again

After a change to the prompt, the tools, the limits or the model. The 45 test questions
have now been seen, so a change that is made because of them needs new ones to measure it.
