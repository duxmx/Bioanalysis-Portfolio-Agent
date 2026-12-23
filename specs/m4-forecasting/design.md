# M4: Forecasting - Design

- **Status:** Agreed
- **Implements:** M4-REQ-01 to M4-REQ-04

## Approach

```
src/portfolio_agent/forecast/
  history.py    what was known on a date: finished, under way, not yet started
  model.py      the fit and its distribution; standard library only
  backtest.py   the monthly cutoffs and scores
  validation.py the same backtest over generated portfolios
  report.py     the tables the document records
src/portfolio_agent/query/
  forecasts.py  forecast_slip, beside the M3 questions
```

`log(actual days / planned days) = overall + CRO effect + type effect + pair effect + noise`

Unfinished work enters as "at least this long" (a censored observation). The
fit alternates two steps until it settles: fill in each unfinished milestone's
expected value given that it is at least that long, then re-estimate the effects.

## What is known on a date

| At the cutoff | Used as |
|---|---|
| Finished by then | its duration |
| The earliest unfinished milestone of a study, planned to have started | under way: at least this long so far |
| Later milestones whose planned start has passed | nothing. They wait on the one before, so their clock has not started |
| Planned start after the cutoff | **nothing, not even the plan** |

The last row matters. In this data a milestone's planned start is the day the
one before it actually finished, so reading a later plan would reveal the
answer.

## Decisions

- **Three effects.** 36 of the 47 CRO and type pairs with history have three or
  fewer finished examples, so a ratio per pair alone would be mostly noise. The
  first version had no pair effect and averaged a CRO that is slow at one type
  over all its work. The pair effect was added on review.
- **Constants.** Each CRO and type effect is shrunk as if it had 5 more average
  examples, and each pair as if it had 3. The first 5 was fixed before any
  backtest. The pair's 3 was chosen, and the 5 kept, on seeds 9000 to 9029.
  Ranges are the middle 50 per cent, and a cutoff needs 20 finished milestones.
- **Stalled work is not forecast.** Nothing that finished ever took that long, so
  history has nothing to say about it.
- **Delays within a study move together.** One quantile is followed through a
  study's remaining milestones. It is simple and exact to compute, and gives
  wider ranges than treating them as independent.
- **The plan baseline** predicts the planned end, or the cutoff if that has passed.

## Alternatives considered

| Option | Why not |
|---|---|
| Ratio per CRO and type pair, and nothing shared | Too few examples |
| Drop unfinished milestones | Learns only from work quick enough to finish |
| Count them as finishing today | Still too short, and looks like data |
| A statistics library | A heavy dependency for about 60 lines |

## Verification

`test_forecast_model.py` (REQ-01, 02), `test_forecast_slip.py` (REQ-03),
`test_forecast_backtest.py` (REQ-04).
