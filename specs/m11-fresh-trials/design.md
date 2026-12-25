# M11: The two forecast gaps - Design

Written and pushed before any outcome of the second set was fetched.

**One correction, also before any outcome was fetched.** The opponent for the dates was first the
plan plus the "typical delay" among trials already due. Trying the code on the first set showed
that this is easy to beat (262 days, against 154 for a year past the plan), so passing it would
have meant little. It was replaced by the harder rule.

## The trials

The 2022 copy, the selection rules, the cutoffs, the last day for outcomes and the way a trial can
stand are those of [M10](../m10-real-records/design.md). One rule is turned around: the sponsor
is **not** classed as industry. That gives 9,898 trials from 1,413 sponsors, counted without
reading an outcome.

## What was learned on the first set

All of this was seen on trials already scored, so none of it is a result.

- **Scoring only finished trials favors early dates.** Counting the others too, up to
  2026-09-01, the model is wrong by 153 days and the plan by 293.
- **That comparison is too easy.** Saying a year past the planned date, or past today if that has gone, gives 154. Beating the
  plan this way shows only that trials run late, so it does not close the gap. The finish rate
  scores 153 too, so a tie is expected.
- **A new method ranks late trials slightly better than the days left:** 0.754 against 0.744.
- On generated portfolios used for development (seeds 9000 to 9029), the product's model ranks
  better (0.65) than the new method (0.57) and the days left (0.47).

## The methods

| Method | What it is |
|---|---|
| the plan | the planned date, or the next day if that has passed |
| a year past the plan | 365 days after the planned date, or after the cutoff if that has passed. The best single delay on the first set, of 180, 365, 540 and 730 days |
| model | the product's model, unchanged |
| finish rate | new, below |
| days left | for lateness only: the fewer days until the planned date, the likelier to be late |

**Finish rate.** For each two weeks before or after a planned date, the share of trials still open
that finished in them. A sponsor or phase that finishes faster or slower than that gets a
multiplier, pulled toward 1 as if it had 5 more finished trials (sponsor) or 20 (phase) at the
usual rate. The chance of being late is the chance of getting from today to the planned date
without finishing.

Its settings were chosen on the first set, in one round of ten variants. The plan's length and
the trial's age were tried as well and left out: the first made it worse, the second changed
almost nothing.

## The two questions, and what closes each gap

1. **Dates.** The error is the days between the forecast and the finish, both taken as no later
   than 2026-09-01, so that a trial still running counts. The gap is closed only if **the model
   beats a year past the plan**. Beating the plan is reported and is not enough.
2. **Chance of being late.** Over trials not yet due at the cutoff, as in M10. The gap is closed,
   for work like this, only if **the finish rate ranks better than the days left**.

Each needs the whole 95% interval on the right side of zero, from 2,000 resamples of whole
sponsors with a fixed seed. Otherwise the two are not told apart, and the gap stays open.

Unknown trials are left out, and everything is given again with them counted as still open.
Reported as well: the error on finished trials only, the finish rate's dates, the model's
ranking, and the mean squared error of each chance of being late.

## The product's own kind of data

On seeds 5000 to 5029, 40 studies each, the product's model is compared with the days left. This
changes nothing in the model and only adds a comparison M4 lacked.

## Decisions

- **The product's forecaster is not changed, whatever the result.** It does better on
  portfolios like the product's, and changing it would make the assistant's 45 answers out of
  date. The finish rate is a tested method for long projects with old plans, and is described
  as that.
