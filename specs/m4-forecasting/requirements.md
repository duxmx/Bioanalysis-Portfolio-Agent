# M4: Forecasting - Requirements

- **Status:** Shipped (frozen)
- **Traces to:** CAP-04, CAP-10
- **Related ADRs:** ADR-0002, ADR-0010

## Problem

"What is likely to slip?" needs a number the database cannot count. It has to
come from a method that can be explained, that is compared with doing nothing,
and that does not flatter itself.

## Requirements

### M4-REQ-01: Separate effects
- **a** Duration is modeled as planned duration, times a CRO effect, times a
  milestone-type effect. No effect is estimated for a pair of the two.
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
- **b** It is compared with the plan, and with the same model trained on finished
  milestones only.
- **c** Milestones still unfinished today are reported and not silently dropped.
- **d** `bpa backtest` prints the result, and `docs/forecasting.md` records it
  whatever it shows. A test keeps the two equal.

## Out of scope

Tuning. The constants in the design were set before the backtest was first run.

## Invariants touched

ADR-0002: the model that answers questions never estimates. This does.
