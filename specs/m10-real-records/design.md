# M10: Forecasts on real records - Design

Written and pushed before any outcome was fetched. Of the 2022 file, only the header and
three rows had been read, to see its columns.

## Correction made before any outcome was fetched

This design first said October 2023 throughout. That is when the file was **uploaded** to the
archive. The latest update in it is of 2022-11-03, and it was made on 2022-11-04. Its page
does not say so, and it was found when the trials were selected. The plan is therefore the
plan as of **November 2022**, and is called that everywhere.

No rule was changed. The date of the copy was already defined as the latest update in it. The
cutoffs were kept, so the plan is 17 to 41 months old at them and not 5 to 29. That leaves
more finished trials to learn from, and makes the plan easier to beat.

## Where a plan comes from

**The plan as of November 2022** is what this test uses, and what every document calls it. It
is not the plan a trial began with. Most of these trials had been running for some time, and
their sponsors had already moved the date for delays so far. Those delays are built into the
plan, so the test is only about what came after.

A current record of a finished trial has only its actual end. The dates once planned are in
its earlier versions, and the registry's documented interface does not return those. The
address its website uses for them refuses scripts, which is respected.

Copies of the whole registry are made by the Clinical Trials Transformation Initiative as
the AACT database. One from November 2022, uploaded in October 2023, is archived in the open:

- **The plan as of November 2022:** `AACT_studies.txt`, 290 MB, <https://doi.org/10.5281/zenodo.10058991>, CC BY 4.0 (confirmed on
  its page on 2026-12-24).
- **Outcome:** the registry's documented interface, version 2, read once, 100 trials to a
  request and one request a second at most.

## Which trials

Decided from the 2022 record:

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
| Planned end | the primary completion date as of November 2022 |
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

**Three ways a trial can stand on 2026-09-01:**

| Its record now | Counted as |
|---|---|
| An actual completion date by then | finished, on that date |
| No actual date by then, and an estimated or actual one after it | still running, and late if the plan as of November 2022 has passed |
| No actual date, and an estimated date that has passed | **unknown** |

An unknown trial may have finished without anyone saying so. Such trials are counted
separately, and are left out of the errors and of the lateness score. The lateness score is
also given with them counted as late. The model still sees them as under way at each cutoff,
because that is what the registry showed at the time.

## The backtest

The code of M4 unchanged: at each cutoff the model learns from what had finished by then
and forecasts what was under way. Cutoffs are the first day of each quarter, from
2024-04-01 to 2026-04-01.

| Method | What it is |
|---|---|
| the plan | the planned date, or the next day if that has passed |
| usual delay | the planned date plus the median delay, in days, among the trials that had finished by that cutoff, or the next day if that has passed |
| usual overrun | the same model with no effects: every trial stretched by the same factor |
| model | as used by `forecast_slip` |

## What is reported

1. **The main result:** the mean error in days of the model, less that of the plan, over
   forecasts whose trial has since finished.
2. The same against the usual delay, which anyone could work out in a spreadsheet, and
   against the usual overrun. The second says whether knowing the sponsor and the phase helps.
3. For all methods: median error, bias, and the error with trials still running counted at
   the least they could be.
4. For the model: the share of outcomes within the range, which should be near 0.5, the
   score of its chance of being late against the share late so far, and its ranking. The last
   two are given without the unknown trials, and again with them counted as late.
5. How many trials were selected, finished, still running, unknown and left out.

Results are given for all sponsors together. No sponsor is named or singled out, in the
results or anywhere else.

**How sure:** a 95% interval for each comparison in 1 and 2, from 2,000 resamples of whole sponsors with a
fixed seed, because one sponsor's trials are alike and one trial is forecast several times.

**What will be said:** the model beats a method if the whole interval is below zero, and is
beaten by it if the whole interval is above. Otherwise the two are not told apart.

## Known before the run

- **A trial is not a milestone at a CRO.** It is years and not weeks, and its end depends
  on recruiting patients.
- **The plan stays that of November 2022 at every cutoff.** Sponsors went on revising it, so
  by a later cutoff they knew better than this. That makes it easier to beat, for every other
  method.
- **Delays before November 2022 are already in it.** That makes it harder to beat than the
  plan a trial began with.
- **Only trials still open in November 2022 are in.** Those that finished sooner are missing,
  so early training data leans toward slow ones.
- **An actual date is used from the day it happened,** although it was reported later.

## The extract

Committed in `evaluation/trials/`, with a description beside it that:

- credits ClinicalTrials.gov and the National Library of Medicine, AACT and the Clinical
  Trials Transformation Initiative, and the person who archived the 2022 copy;
- gives the date of each source and the date it was processed;
- lists every change made: which trials and columns were kept, sponsors replaced by numbers,
  and months turned into days;
- says that it is a frozen copy, is not kept current, and is not a source for anything about
  these trials.

## Decisions

- **One day of work.** If something here does not fit in it, it is left out and said to be.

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
