# M10: Forecasts on real records - Design

Written and pushed before any outcome was fetched. Of the 2023 file, only the header and
three rows had been read, to see its columns.

## Where a plan comes from

A current record of a finished trial has only its actual end. The date once planned is in
its earlier versions, and the registry's documented interface does not return those. The
address its website uses for them refuses scripts, which is respected.

Copies of the whole registry are made by the Clinical Trials Transformation Initiative as
the AACT database. One from October 2023 is archived in the open:

- **Plan:** `AACT_studies.txt`, 290 MB, <https://doi.org/10.5281/zenodo.10058991>, CC BY 4.0.
- **Outcome:** the registry's documented interface, version 2, read once.

## Which trials

Decided from the 2023 record:

1. interventional, in phase 1, 1/2, 2, 2/3 or 3, with a sponsor classed as industry;
2. recruiting, active and not recruiting, or enrolling by invitation;
3. already started, by its start date;
4. a primary completion date marked as anticipated, later than the date of the copy;
5. updated in the 12 months before that date, so that the plan was being kept.

The date of the copy is the latest update date in it.

## How a trial becomes a milestone

| The model's term | Here |
|---|---|
| Milestone | from the trial's start to its primary completion, one for each trial |
| Planned end | the primary completion date in the 2023 copy |
| Actual end | the primary completion date now, if marked as actual |
| CRO | the lead sponsor, by its exact name |
| Type | the phase |

A date given only as a month becomes its last day, as AACT does, in both sources.

**Outcomes count up to 2026-09-01.** Later ones are treated as not known yet, because
sponsors report with a delay.

**Trials that were terminated, withdrawn or suspended are left out** of the main result:
stopping early is not finishing. This uses hindsight, since nobody knew it at the time, so
the result is also given with terminated trials counted as finished on their actual date.
A trial whose record is gone, or has no usable date, is left out and counted.

## The backtest

The code of M4 unchanged: at each cutoff the model learns from what had finished by then
and forecasts what was under way. Cutoffs are the first day of each quarter, from
2024-04-01 to 2026-04-01.

| Method | What it is |
|---|---|
| the plan | the planned date, or the next day if that has passed |
| usual overrun | the same model with no effects: every trial stretched by the same factor |
| model | as used by `forecast_slip` |

## What is reported

1. **The main result:** the mean error in days of the model, less that of the plan, over
   forecasts whose trial has since finished.
2. The same against the usual overrun. This says whether knowing the sponsor and the phase
   helps.
3. For all methods: median error, bias, and the error with unfinished trials counted at
   the least they could be.
4. For the model: the share of outcomes within the range, which should be near 0.5, the
   score of its chance of being late against the share late so far, and its ranking.

**How sure:** a 95% interval for 1 and 2, from 2,000 resamples of whole sponsors with a
fixed seed, because one sponsor's trials are alike and one trial is forecast several times.

**What will be said:** the model beats a method if the whole interval is below zero, and is
beaten by it if the whole interval is above. Otherwise the two are not told apart.

## Known before the run

- **A trial is not a milestone at a CRO.** It is years and not weeks, and its end depends
  on recruiting patients.
- **The plan is that of October 2023 throughout.** Sponsors revise it, so at a later cutoff
  they knew better than this. That makes the plan easier to beat, for both other methods.
- **Only trials still open in October 2023 are in.** Those that finished sooner are missing,
  so early training data leans toward slow ones.
- **An actual date is used from the day it happened,** although it was reported later.

## Decisions

- **Industry sponsors only.** They are closest to the portfolios this project is about.
- **Quarterly, not monthly.** Trials move slowly, and neighboring months would repeat each
  other.
- **The code is tried on invented records first,** so that a defect is found before the
  real ones are seen.

## Alternatives considered

| Option | Why not |
|---|---|
| Current records only | No plan to compare with |
| Acting as a browser to read record histories | The registry refuses scripts there |
| Several AACT copies, for newer plans | They need an account, and one copy is enough for a fair test |
