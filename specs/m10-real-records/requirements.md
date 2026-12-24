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
- **a** For each trial, the plan is the plan as of November 2022, and the outcome is what the
  registry says now. A later plan is never used.
- **b** Who is in is decided from the 2022 record alone, by the rules in `design.md`.
- **c** What was left out, and why, is counted and reported.
- **d** The extract is small, committed and has no names or free text (ADR-0014). Its
  description credits both sources, gives the dates processed, lists every change, and says
  that it is a frozen copy.

### M10-REQ-02: The test
- **a** The scoring rules in `design.md` are pushed before any outcome is fetched.
- **b** The model is used as it is: same code, same settings. Nothing is tuned on these
  records.
- **c** It is compared with the plan as of November 2022, with that plan plus the usual delay
  in days, and with that plan stretched by the usual overrun.
- **d** The first run is the result. If a defect in the code makes a second one necessary,
  both are reported, with what changed.
- **e** A trial whose estimated date has passed with no actual date is unknown. It is counted
  separately, left out of the lateness score, and also reported as if it were late.

### M10-REQ-03: The report
- **a** `docs/forecasting.md` has the result, its uncertainty, and what it does and does not
  say about bioanalytical milestones. No sponsor is named.
- **b** Other documents that describe the forecasts, or say that all data is synthetic,
  are corrected to match.
- **c** Anyone can compute the result again from the committed extract, with no key and no
  network.

### M10-REQ-04: Checked after the result
Added in review, once the result was known. Reported in a section that says so, and computed by
the same script. The result, the model and its scores do not change.

- **a** The model's lateness ranking is compared with using only the days left until the planned
  date, with an interval from resampling sponsors.
- **b** The error is shown by cutoff, with the share of trials scored.
- **c** The share of trials finished by each method's date is given, unfinished ones included.

## Out of scope

Improving the model, forecasts for these trials on the pages, and anything about their
medical results.
