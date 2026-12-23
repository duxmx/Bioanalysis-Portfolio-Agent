# Forecasting

How `forecast_slip` predicts a finish date, how good it was on past dates, and
where not to trust it. The decision is
[ADR-0010](adr/0010-forecasts-learn-from-unfinished-work.md).

**In short:** on generated portfolios the model had never seen, its dates were
wrong by 4.36 days on average, against 5.43 for the plan. Its chance of being
late was a little better than quoting the overall share late: 0.228 against
0.242, where lower is better. **All of this data is synthetic, and the model has
the same shape as the generator that made it.** Nothing here says how it would do
on real studies.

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
suits this generator better than it would suit real CROs.

## Limits

- **The data is synthetic.** See above. A backtest on real data is separate work.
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
