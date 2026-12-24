# M10: Forecasts on real records - Requirements

- **Status:** Agreed
- **Traces to:** CAP-04
- **Related ADRs:** ADR-0007, ADR-0008, ADR-0010, ADR-0014

## Problem

The forecaster beats the plan on data from a generator with the same shape as the model.
Nothing shows that it would on real work. This milestone finds out, and reports the answer
whichever way it goes.

## Requirements

### M10-REQ-01: The data
- **a** For each trial, the plan is what the registry said in October 2023, and the outcome
  is what it says now. A later plan is never used.
- **b** Who is in is decided from the 2023 record alone, by the rules in `design.md`.
- **c** What was left out, and why, is counted and reported.
- **d** The extract is small, committed, has no names or free text (ADR-0014), and says
  where it came from, when, and what was changed.

### M10-REQ-02: The test
- **a** The scoring rules in `design.md` are pushed before any outcome is fetched.
- **b** The model is used as it is: same code, same settings. Nothing is tuned on these
  records.
- **c** It is compared with the plan, and with one simpler method: the plan stretched by
  the usual overrun.
- **d** The first run is the result. If a defect in the code makes a second one necessary,
  both are reported, with what changed.

### M10-REQ-03: The report
- **a** `docs/forecasting.md` has the result, its uncertainty, and what it does and does not
  say about bioanalytical milestones.
- **b** Other documents that describe the forecasts, or say that all data is synthetic,
  are corrected to match.
- **c** Anyone can compute the result again from the committed extract, with no key and no
  network.

## Out of scope

Improving the model, forecasts for these trials on the pages, and anything about their
medical results.
