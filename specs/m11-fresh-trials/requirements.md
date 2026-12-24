# M11: The two forecast gaps - Requirements

- **Status:** Agreed
- **Traces to:** CAP-04
- **Related ADRs:** ADR-0010, ADR-0014, ADR-0015

## Problem

M10 found that the forecaster's dates were worse than the plan's on real trials that finished,
and that its chance of being late did not beat sorting by the planned date. This milestone
tries to close both, on trials nobody has looked at, and says so if it cannot.

## Requirements

### M11-REQ-01: A fair test
- **a** Methods are developed only on the first extract. The rules, the methods and what counts
  as closing a gap are pushed before any outcome of the second is fetched.
- **b** The second extract follows ADR-0014 and ADR-0015.
- **c** The test is run once. If a defect makes a second run necessary, both are reported.

### M11-REQ-02: What is compared
- **a** Dates are scored on unfinished trials too, against the plan and against the plan plus the
  typical delay.
- **b** The chance of being late is compared with the days left until the planned date.
- **c** The same rule is compared with the product's model on the generated portfolios.

### M11-REQ-03: The report
- **a** `docs/forecasting.md` has the result, whichever way it goes, beside that of M10. The
  result of M10 is not changed.
- **b** Other documents are corrected to match.
- **c** Anyone can compute it again with no key and no network.

## Out of scope

Changing the product's forecaster, and accuracy on real CRO milestones, for which there is no
data.
