# Forecasting

How `forecast_slip` predicts a finish date, how good it was on past dates, and
where not to trust it. The decision is
[ADR-0010](adr/0010-forecasts-learn-from-unfinished-work.md).

**In short:** on generated portfolios the model had never seen, its dates were
wrong by 4.36 days on average, against 5.43 for the plan. Its chance of being
late was a little better than quoting the overall share late: 0.228 against
0.242, where lower is better. That data is synthetic, and the model has the same
shape as the generator that made it.

**On real records its dates were worse than the plan.** On public clinical trials
that finished, they were wrong by 472 days on average, against 253 for the plan.
Its chance of being late beat a flat guess there, 0.176 against 0.251, but did not
beat a simple rule based on how near the planned date is. A
[second test](#a-second-test-on-fresh-trials), on trials nobody had looked at, tried to
close both gaps and did not.

## The method

A milestone's expected duration is its planned duration, times three effects: how
its CRO usually compares with plan, how its type does, and what is particular to
that CRO on that type. 36 of the 47 CRO and type pairs with history have three or
fewer finished examples, so every effect is pulled toward "no effect", as if it
had more average examples than it has: 5 for a CRO or a type, and 3 for a pair.

A milestone still under way counts as evidence that it takes *at least this long*.

**Stalled work.** If a milestone has been under way for longer, against its plan,
than anything that ever finished, it is left out of training. It is returned with
`stalled: true` and the reason, and no predicted date. Milestones waiting on it
are listed without a forecast.

Otherwise a forecast gives a date, a range holding the middle half of likely
outcomes, the chance of finishing late, and the evidence behind it.

## How the backtest works

`bpa backtest` goes back to the first of each month, trains on what was known
then, forecasts every milestone under way, and compares with what happened.

- **Error** and **bias** cover milestones that have since finished. A positive
  bias means work took longer than forecast.
- **Error with unfinished, at least** adds those still open, each counted as wrong
  by the days since its predicted date. The true error is larger.
- **In range** should be near 0.5.
- **Late score** is the mean squared error of the chance of being late. Lower is
  better. It covers only milestones not yet due at the cutoff, because one already
  overdue is certain to be late.
- **Ranking** is the chance that a late milestone was ranked above one on time
  (AUC). 0.5 is no better than guessing.
- **First model** is the version before the pair effect and the stalled rule.
- **Share late so far** always quotes the share of finished work that was late.

Stalled milestones are left out for every method, so all are scored on the same
ones.

## Results

### The committed dataset

149 forecasts at 18 monthly cutoffs, 2025-06-01 to 2026-11-01. 20 are of milestones still unfinished, and 128 are scored on lateness. 14 more were left out as stalled, of which 0 finished later.

| Method | Error, days | Bias, days | Error with unfinished, at least | In range | Late score | Ranking |
|---|---|---|---|---|---|---|
| the plan | 5.78 | +4.52 | 13.76 |  |  |  |
| share late so far |  |  |  |  | 0.250 | 0.56 |
| first model | 6.10 | -0.84 | 13.38 | 0.54 | 0.223 | 0.58 |
| model, finished work only | 4.72 | +0.35 | 12.63 | 0.46 | 0.203 | 0.69 |
| model | 4.74 | +0.22 | 12.61 | 0.48 | 0.204 | 0.68 |

This dataset was looked at while the model was changed, so it is not a fair test.

### Thirty portfolios nobody had looked at

`bpa backtest --seeds 5000-5029`

Seeds 5000 to 5029, 40 studies each: the average of 30 portfolios. 4332 forecasts in all, 3732 scored on lateness. 434 more were left out as stalled, of which 5 finished later.

| Method | Error, days | Bias, days | Error with unfinished, at least | In range | Late score | Ranking |
|---|---|---|---|---|---|---|
| the plan | 5.43 | +4.31 | 13.14 |  |  |  |
| share late so far |  |  |  |  | 0.242 | 0.44 |
| first model | 5.50 | +0.05 | 12.60 | 0.56 | 0.239 | 0.55 |
| model, finished work only | 4.38 | +0.93 | 11.89 | 0.50 | 0.227 | 0.64 |
| model | 4.36 | +0.77 | 11.86 | 0.51 | 0.228 | 0.64 |

The model's date error was lower than the plan's in 30 of 30 portfolios, and lower than the first model's in 30. Its late score was lower than the share late so far in 24, and lower than the first model's in 28.

### The same with more history

`bpa backtest --seeds 5000-5029 --studies 120`

Seeds 5000 to 5029, 120 studies each: the average of 30 portfolios. 14554 forecasts in all, 12553 scored on lateness. 1328 more were left out as stalled, of which 13 finished later.

| Method | Error, days | Bias, days | Error with unfinished, at least | In range | Late score | Ranking |
|---|---|---|---|---|---|---|
| the plan | 5.53 | +4.47 | 12.79 |  |  |  |
| share late so far |  |  |  |  | 0.234 | 0.46 |
| first model | 5.18 | +0.31 | 11.85 | 0.58 | 0.226 | 0.59 |
| model, finished work only | 3.57 | +0.92 | 10.73 | 0.52 | 0.205 | 0.70 |
| model | 3.55 | +0.77 | 10.69 | 0.53 | 0.205 | 0.70 |

The model's date error was lower than the plan's in 30 of 30 portfolios, and lower than the first model's in 30. Its late score was lower than the share late so far in 30, and lower than the first model's in 30.

### What they show

- **The model beats the plan on dates,** by about one day in five and a half.
  With three times the history, by about two.
- **The gain comes from the pair effect.** The first model was no better than the
  plan on 40 studies.
- **On lateness the gain is small.** A ranking of 0.64 is better than guessing,
  and is not something to act on alone. More history helps here too.
- **Learning from unfinished work now adds almost nothing.** With stalled work
  left out, training on finished work alone does as well.
- **Work called stalled rarely finished:** 5 of 434 did, in the 40-study run.
  That partly reflects how the generator makes late studies.

## Real trials

`python scripts/backtest_trials.py`

The model was run, unchanged, on 6,850 industry trials from ClinicalTrials.gov that
were open in November 2022. **The plan as of November 2022** is the primary completion
date each had in the registry then. It is not the plan the trial began with: delays up
to that point are already built into it. The outcome is what the registry said on
2026-12-24, counted up to 2026-09-01. The lead sponsor stands in for the CRO and the
phase for the type of milestone.

A trial whose estimated date has passed, with no actual date, is **unknown**. It may
have finished without anyone saying so. These are counted separately.

The rules were [written down](../specs/m10-real-records/design.md) before any outcome
was fetched, and this is the first run. The records and their sources are in
[`evaluation/trials/`](../evaluation/trials/README.md).

6850 trials were selected. By 2026-09-01, 3831 had finished, 933 were still running and 683 were unknown. 1399 had been stopped early and 4 had no usable date, and are left out. The rest have 1795 sponsors.

21075 forecasts at 9 quarterly cutoffs, 2024-04-01 to 2026-04-01: 6573 for trials that have since finished, 8386 for trials still running and 6116 for unknown ones. 53 more were left out as stalled. 2287 trials had finished by the first cutoff.

| Method | Mean error, days | Median error | Bias | Error with those still running, at least |
|---|---|---|---|---|
| the plan as of November 2022 | 253 | 184 | +131 | 308 |
| plus the usual delay | 253 | 185 | +129 | 307 |
| times the usual overrun | 724 | 556 | -699 | 343 |
| model | 472 | 324 | -417 | 250 |

| The model against | Difference in mean error, days | 95% interval | Result |
|---|---|---|---|
| the plan as of November 2022 | +219.7 | +187.7 to +251.3 | the model is worse |
| plus the usual delay | +219.3 | +187.6 to +251.0 | the model is worse |
| times the usual overrun | -251.5 | -299.7 to -201.3 | the model is better |

| Chance of being late | Forecasts | Score, share late so far | Score, model | Ranking, model |
|---|---|---|---|---|
| without the unknown trials | 4213 | 0.251 | 0.176 | 0.72 |
| with them counted as late | 4876 | 0.251 | 0.154 | 0.74 |

The model's range held 37% of the outcomes. It should hold about half.

With the 1326 terminated trials counted as finished, the differences are +223.6 (+200.4 to +247.4) against the plan as of November 2022; +223.0 (+199.9 to +246.9) against plus the usual delay; -218.4 (-259.5 to -172.0) against times the usual overrun.

"Plus the usual delay" is the planned date plus the median delay, in days, of the trials
finished by then. "Times the usual overrun" is the same model without the sponsor and
the phase. The intervals come from resampling whole sponsors.

### What it shows

- **On trials that finished, the model's dates are clearly worse than the plan's,** and
  than adding the usual delay. Its dates were too late by more than a year on average.
- **It would have been wrong to expect otherwise from the generated data.** There it won
  in 30 of 30 portfolios, because the generator delays work the way the model assumes.
- **Knowing the sponsor and the phase does help.** Without them the same model is worse
  still.
- **Its chance of being late beat a flat guess,** but not a simple rule based on how near
  the planned date is. See [Checked after the result](#checked-after-the-result).
- **Its range is too narrow or in the wrong place:** it held 37% of the outcomes of
  trials that finished, and not half.

### Why, as far as can be told

This was looked at after the result, so it is an explanation and not a finding.

At the first cutoff the typical finished trial had taken 1.00 times its planned duration,
and at the last 1.05 times. The model stretched them all by about 1.4 to 1.5 times before
the sponsor and phase came in. Three things push it that way. Unfinished work counts as
evidence of delay, and 683 unknown trials never stop counting. It assumes that delay grows
with the length of the plan, and these plans are years long. And it takes the whole trial as
open to delay, although the part before November 2022 was already over.

The errors are also only of trials that finished, which favors early dates. Counting those
still running at the least they could be wrong, the model has the lowest figure, 250 days
against 308. That is a minimum and not an error, so it does not rescue the result.

**The model was not changed afterward.** Fitting it to these trials would use up the only
real test there is.

### Checked after the result

These checks were chosen after the result was known, in review. They explain it and do not
replace it. The same script computes them, and no figure above was changed.

**Is its chance of being late better than a simple rule?** The rule is: the fewer days left
until the planned date, the likelier a trial is to be late. It uses nothing but the plan.
Both were scored on the same forecasts, unknown trials left out.

| Ranking of late trials above ones on time | AUC |
|---|---|
| model | 0.719 |
| days left until the planned date | 0.744 |

The model less the rule: -0.024, 95% interval -0.050 to +0.004, over 4213 forecasts.

The model is not better than the rule. The interval includes zero, so it is not shown to be
worse either. It beat a flat guess, but anyone could do as well by sorting on the planned
date.

**What the error leaves out.** Only a trial that has finished has an error. At later cutoffs
there was less time to finish, so fewer were scored:

| Cutoff | Forecasts | Share scored | Error of the plan, days | Error of the model, days |
|---|---|---|---|---|
| 2024-04-01 | 3149 | 49% | 288 | 406 |
| 2024-07-01 | 2897 | 44% | 277 | 429 |
| 2024-10-01 | 2660 | 39% | 262 | 440 |
| 2025-01-01 | 2440 | 34% | 249 | 457 |
| 2025-04-01 | 2272 | 29% | 232 | 501 |
| 2025-07-01 | 2116 | 24% | 215 | 553 |
| 2025-10-01 | 1958 | 18% | 184 | 590 |
| 2026-01-01 | 1839 | 13% | 160 | 702 |
| 2026-04-01 | 1744 | 8% | 147 | 852 |

Scoring only finished trials favors early dates. The ones scored are those that ended soonest,
and a method that says "soon" is close to them. A trial that is years late is missing, and so is
the error of the method that expected it on time. A date after 2026-09-01 can only be scored if
the trial ended before it, so it always counts as too late. The model gives many such dates, and
its error grows as the share scored falls, while the plan's shrinks.

**How many had finished by the date they were given?** This counts unfinished trials too. It
takes the trials not yet due at the cutoff, and each method's dates up to 2026-09-01. A date in
the middle of what is likely should have about half finished by then.

| Method | Dates given | Trials finished by then | With unknown trials as not finished |
|---|---|---|---|
| the plan as of November 2022 | 3904 | 19% | 16% of 4540 |
| model | 1398 | 51% | 45% of 1577 |

By this measure the plan's dates were much too early, and the model's were about where a middle
date should be. Two cautions. The rows are not of the same trials, because the model gave far
fewer dates in that time. And it shows how often a date was met, not how close it was.

So the plan had the smaller error on trials that finished, and was still a date that most of these
missed. Neither is a date to promise.

### What it does not show

- **A trial is not a bioanalytical milestone.** It takes years and not weeks, and its end
  depends on recruiting patients. This is evidence that the model does not carry over to
  real work by itself, and not a measure of its error on CRO milestones.
- **The plan is 17 to 41 months old at the cutoffs.** Sponsors went on revising it.
  That made it easier to beat, and it still won.
- **1,399 trials that were stopped early are left out,** which nobody could have done at
  the time. Counting terminated ones as finished gives the same answer.
- **Trials that finished before November 2022 are missing,** so early training data
  leans toward slow ones.

## A second test, on fresh trials

`python scripts/backtest_fresh_trials.py`

The first test left two gaps: the dates, and the chance of being late. This one tried to close
them on 9,898 other trials from the same 2022 copy, whose sponsors are not classed as industry.
The [rules](../specs/m11-fresh-trials/design.md) and the methods were pushed before any of their
outcomes was fetched.

Two things are new:

- **The error counts unfinished trials.** The forecast and the finish are both taken as no later
  than 2026-09-01.
- **A second method, the finish rate.** For each two weeks before or after a planned date, it
  takes the share of open trials that finished in them, adjusted for the sponsor and the phase.
  It was developed on the first set of trials.

9898 trials were selected. By 2026-09-01, 4525 had finished, 2549 were still running and 1600 were unknown. 1214 had been stopped early and 10 had no usable date, and are left out. The rest have 1351 sponsors. 32889 forecasts, or 47120 with those of unknown trials.

| Dates | Error, unfinished trials included | With unknown trials as open | Finished trials only |
|---|---|---|---|
| the plan as of November 2022 | 337 | 380 | 271 |
| a year past the plan | 147 | 152 | 270 |
| model | 116 | 99 | 959 |
| finish rate | 110 | 78 | 879 |

| Dates of | Against | Difference in days | 95% interval | Result |
|---|---|---|---|---|
| model | a year past the plan | -30.9 | -44.2 to -17.0 | better |
| model | the plan as of November 2022 | -221.3 | -251.0 to -189.9 | better |
| finish rate | a year past the plan | -37.2 | -51.9 to -21.9 | better |

| Chance of being late | Ranking | With unknown trials as open | Squared error |
|---|---|---|---|
| days left | 0.737 | 0.739 |  |
| model | 0.671 | 0.698 | 0.162 |
| finish rate | 0.738 | 0.753 | 0.148 |

| Ranking of | Against | Difference | 95% interval | Result |
|---|---|---|---|---|
| finish rate | days left | +0.001 | -0.025 to +0.027 | not told apart |
| model | days left | -0.066 | -0.098 to -0.036 | worse |

Lateness is scored on 7140 forecasts, 80% of them late. With unknown trials as open, the differences in the order above are -53.3 (-61.1 to -45.2) days; -281.1 (-297.7 to -264.5) days; -73.7 (-81.4 to -65.6) days; +0.014 (-0.005 to +0.033); -0.041 (-0.066 to -0.015).

This is the second run. The first had a defect in the finish rate, and is in
[`results.md`](../specs/m11-fresh-trials/results.md). The figures of the other methods were the
same in both.

### Was the gap in dates closed?

**No, although the model passed the test set for it.** The bar was a rule that says "a year past
the plan", and the model beat it by 31 days. After the result, it was compared with an answer
that has no information in it at all:

Always answering "not before 2026-09-01" is wrong by 111 days. 30% of the forecasts are of trials that had finished by then.

| Dates of | Against | Difference in days | 95% interval | Result |
|---|---|---|---|---|
| model | not before the end | +5.2 | +1.4 to +9.0 | worse |
| finish rate | not before the end | -1.0 | -2.4 to -0.0 | better |

Most of these trials had not finished, so any method that gives late dates does well. The model
does slightly worse than never giving a date. The finish rate is ahead by a day, which is of no
use to anyone. The bar was too low. "Never" had already been tried on the first set, where it did
worse than the model, and it should have been in the rules.

### Was the gap in lateness closed?

**No.** The finish rate and the days left ranked late trials equally well. The model did worse
than the days left. The planned date itself says most of what can be known here.

### The product's own kind of data

Over 30 generated portfolios, the product's model ranked late work at 0.64 on average, and the days left at 0.49. The model ranked better in 28.

These are seeds 5000 to 5029, with 40 studies each. So on portfolios shaped like the product's,
its chance of being late does say more than the planned date. Those portfolios are generated,
with delays that depend on the CRO and the type of work. Whether real ones are like that is not
known.

### What follows

- **The product's forecaster was not changed.** Nothing tested here is better for its data.
- **The model cannot see why work is late.** It knows only who is doing it, what type it is and
  its dates. Real delays also come from things that are not in this data, such as slow patient
  recruitment, late samples or a method that has to be repeated. Records of those causes would
  probably help more than another method.
- **Work on forecasting stops here.** Both sets of trials are used up. What is missing is not
  another method but records of real CRO milestones, with the plans as they were at the time.

## How the model came to be this one

The order matters, because a model changed after seeing its score can look better
than it is.

1. The first model had only CRO and type effects. Its settings were written down
   before any backtest. On the committed dataset it did not beat the plan:

   | Method | Error, days | Bias, days | Error with unfinished, at least | In range | Late score |
   |---|---|---|---|---|---|
   | the plan | 5.8 | +4.5 | 19.0 | | |
   | first model, finished work only | 5.6 | -0.1 | 18.6 | 0.53 | 0.171 |
   | first model | 6.1 | -0.8 | 18.3 | 0.54 | 0.177 |
   | share late so far | | | | | 0.241 |

   That run had 163 forecasts, stalled work included. Its late score is not
   comparable with the ones above: 33 of the 161 milestones it scored were already
   due, so calling them late was not a prediction.
2. **The pair effect was added after that result, and after looking at how the
   generator creates delays.** It gives a CRO a delay on particular types of work,
   which is exactly what a pair effect describes. The model was told where to look.
3. **Its settings were chosen on seeds 9000 to 9029, in a prototype.**
4. **It was checked on seeds 5000 to 5029,** run for the first time after the code
   was committed, and not changed afterward. The generator's delays were never
   changed.

So the unseen seeds rule out luck and tuning. They do not rule out that the model
suits this generator better than it would suit real CROs. On real trials it did not
beat the plan.

## Limits

- **It does not carry over to real work as it is.** See [Real trials](#real-trials).
  Everything else in this document is about synthetic data.
- **The backtest cannot see the worst cases.** A milestone that never finished has
  no error to measure, only a minimum, and the stalled ones are left out.
- **"Stalled" is a comparison, not a diagnosis.** It means longer than anything on
  record. With little history the record is short, and slow work may be called
  stalled too soon.
- **A pair with no history is understated.** Part of a slow CRO's effect is
  credited to the pairs already seen, so a type it has never done is forecast
  closer to average than it should be.
- **Only work under way is backtested.** The source keeps no history of plans, and
  a later milestone's planned start is the day the one before it finished. Using
  it at a cutoff would reveal the answer. Forecasts for milestones not yet started
  are therefore untested.
- **Past study statuses are unknown.** At a cutoff every unfinished study counts as
  running, although some may already have been on hold or stopped.
- **The forecasts overlap.** One milestone can be scored at several cutoffs, so
  there is less evidence than the number of forecasts suggests.
- **Milestones are assumed to run one after another,** and the source records no
  actual start, so duration runs from the planned one.
