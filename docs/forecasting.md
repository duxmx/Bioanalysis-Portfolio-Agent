# Forecasting

How `forecast_slip` predicts a finish date, how good it was on past dates, and
where not to trust it. The decision is
[ADR-0010](adr/0010-forecasts-learn-from-unfinished-work.md).

## The method

A milestone's expected duration is its planned duration, times how its CRO
usually compares with plan, times how its type usually does. The two effects are
estimated separately, because 36 of the 47 CRO and type pairs with history have
three or fewer finished examples. An effect with few examples is pulled toward
"no effect".

A milestone still under way counts as evidence that it takes *at least this
long*. Training on finished milestones alone would leave out the slowest work.
On today's data it puts the typical milestone at 1.06 times its plan. With the
work under way included, it is 1.15.

Each forecast gives a date, a range holding the middle half of likely outcomes,
the chance of finishing late, and the evidence behind it.

## The backtest

`bpa backtest` goes back to the first of each month, trains on what was known
then, forecasts every milestone under way, and compares with what happened.

163 forecasts of 105 milestones at 18 monthly cutoffs, 2025-06-01 to 2026-11-01. For 34 of the forecasts, the milestone is still unfinished.

| Method | Mean error, days | Mean bias, days | Error with unfinished, at least | In range | Late score |
|---|---|---|---|---|---|
| the plan | 5.8 | +4.5 | 19.0 |  |  |
| model, finished work only | 5.6 | -0.1 | 18.6 | 0.53 | 0.171 |
| model | 6.1 | -0.8 | 18.3 | 0.54 | 0.177 |
| share late so far | | | | | 0.241 |

- **Mean error** and **bias** cover milestones that have since finished. A
  positive bias means work took longer than forecast.
- **Error with unfinished, at least** adds those still open, each counted as
  wrong by the days since its predicted date. The true error is larger.
- **In range** should be near 0.5.
- **Late score** is the mean squared error of the chance of being late. Lower is
  better, and 0.25 is what always saying 50 per cent would score.

### What it shows

- **On dates, the model is about as good as the plan, not better.** It is 0.3
  days worse on finished milestones and 0.7 days better with the unfinished ones
  included. Neither is a difference to rely on.
- **It removes the plan's bias.** Work finished 4.5 days later than planned on
  average, and 0.8 days earlier than the model said.
- **Its chance of being late is useful.** It scores 0.177, against 0.241 for
  always quoting the share late so far.
- **Learning from unfinished work costs accuracy on what finished** and gains it
  on what did not. Only the second is visible in the "at least" column.

So use it to rank what is likely to slip, and not to promise a date.

## Limits

- **The backtest cannot see the worst cases.** A milestone that never finished
  has no error to measure, only a minimum. Those are the ones that matter most.
- **Very late work is forecast too early.** The model treats anything overdue as
  about to finish. One sample receipt planned for 20 days has been open for 239,
  and its forecast is 12 more. Read a long-overdue milestone as stalled, whatever
  date is given.
- **A few such cases widen every range.** They double or triple the estimated
  spread on today's data, so live ranges are wider than most of those backtested.
- **Only work under way is backtested.** The source keeps no history of plans,
  and a later milestone's planned start is the day the one before it finished.
  Using it at a cutoff would reveal the answer. Forecasts for milestones not yet
  started are therefore untested.
- **Past study statuses are unknown.** At a cutoff every unfinished study counts
  as running, although some may already have been on hold or stopped.
- **The forecasts overlap.** One milestone can be scored at several cutoffs, so
  there is less evidence than the number of forecasts suggests.
- **Milestones are assumed to run one after another,** and the source records no
  actual start, so duration runs from the planned one.
- **A CRO slow at one type only is averaged** over all its work.
- **The data is synthetic.** This is a result about this dataset, not about real
  CROs.

The model's constants were written into the plan before the backtest was first
run, and were not changed after it.
