# M4: Forecasting - Requirements

- **Status:** Shipped (frozen)
- **Traces to:** CAP-04, CAP-10
- **Related ADRs:** ADR-0002, ADR-0010

## Problem

"What is likely to slip?" needs a number the database cannot count. It has to
come from a method that can be explained, that is compared with doing nothing,
and that does not flatter itself.

## Requirements

Requirements marked (review) were added after the first backtest was seen.

### M4-REQ-01: Separate effects
- **a** Duration is modeled as planned duration, times a CRO effect, times a
  milestone-type effect, times an effect of the pair (review).
- **b** An effect with few examples is pulled toward no effect. An unmapped or
  unseen CRO gets none.

### M4-REQ-02: Unfinished work counts
- **a** A milestone still under way is evidence that it takes at least this long,
  and the model learns from it.
- **b** Unfinished milestones of stopped studies are excluded and those on hold
  included, as for overdue (M3).

### M4-REQ-03: `forecast_slip`
- **a** For each open milestone of a study, a CRO, or everything: a predicted
  date, a range, and the chance of finishing after its planned end.
- **b** It never predicts a date already past, and a late milestone's delay
  carries into those after it.
- **c** It returns its evidence: each effect, how many finished and unfinished
  milestones each rests on, and the planned duration.
- **d** A milestone that cannot be forecast is listed with the reason.

### M4-REQ-04: Backtest
- **a** At each monthly cutoff the model sees only what was known by then.
- **b** It is compared with the plan, with the same model trained on finished
  milestones only, and with the share late so far and the first model (review).
- **c** Milestones still unfinished today are reported and not silently dropped.
- **d** `bpa backtest` prints the result, and `docs/forecasting.md` records it
  whatever it shows. A test keeps the two equal.

- **e** Lateness is scored only on milestones not yet due at the cutoff, with a
  ranking measure (AUC) beside the score (review).
- **f** The same backtest runs over 30 generated portfolios whose seeds, 5000 to
  5029, were never used to choose anything, at 40 and at 120 studies (review).

### M4-REQ-05: Stalled work (review)
- **a** A milestone under way for longer, against its plan, than any finished
  example is left out of training.
- **b** It is returned as stalled, with the reason and no predicted date.

## Out of scope

Tuning on seeds 5000 to 5029, changing the generator's delays, and real data,
which gets its own backtest after M7.

## Invariants touched

ADR-0002: the model that answers questions never estimates. This does.
