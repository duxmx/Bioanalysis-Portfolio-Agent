# For scientists: what these figures say, and what they do not

One page for bioanalytical scientists whose studies appear here. Everything is a
demonstration on made-up data.

## What it is

A view across outsourced bioanalytical studies (PK, ADA and biomarker) that reads two
sources: the project plan, and the sample tracker. It shows which labs keep to their
plans, which milestones are likely to be late, and which records do not add up. A language
model can answer questions about the same data. It can read and change nothing.

## What it is not

**It says nothing about the quality of the science.** It has dates and sample counts. It
has no concentrations, titers, calibration curves, failed runs, reanalysis or stability
data. A lab that is on time is on time, and no more than that. "Data QC" here is a
milestone that has an end date, not a result.

## What the figures rest on

- **Milestones** run in one order: method transfer, sample receipt, sample analysis, data
  QC, report, closeout. Real studies overlap and repeat steps. This does not show it.
- **Samples** are three counts for each study: expected, received and analyzed. "Awaiting
  analysis" is received minus analyzed. Nothing is known about single samples.
- **On time** counts late work that is still open against the lab, so leaving work open
  cannot improve the rate.
- **Small numbers are shown as they are.** Many rates rest on fewer than 20 milestones. The
  count is beside the rate, and there are no significance tests.

## How a forecast is made

The planned duration is multiplied by three factors, learned from past work: how that lab
usually compares with plan, how that type of milestone does, and what is particular to that
lab on that type. Most combinations have three or fewer finished examples, so each factor
is pulled toward "no effect" until there is evidence. A milestone still under way counts as
evidence that it takes at least that long.

On 30 generated portfolios that the model had not seen, its dates were wrong by 4.36 days on
average, against 5.43 for the plan. The data came from a generator that the model was
improved against. On real public clinical trials the same model did worse than the plan: on
trials that finished, it was wrong by 472 days on average, against 253. So read a forecast
date as a prompt to ask, and not as a better date than the plan's. Its chance of being late
did not beat a simple rule based on how near the planned date is. A second test on other
trials found the same.
[`forecasting.md`](forecasting.md) has the method and every result.

## What happens to a record that does not make sense

It is reported and never repaired. An unknown lab name, a missing date or a sample record
for a study that does not exist stays empty or unmatched, with the original value kept
beside it. When something about your study looks wrong, the source is where to correct it.

## What to be careful with

- An answer from the assistant can be wrong, or right and incomplete. Each one lists what
  it looked up.
- It is not validated software and makes no compliance claim. It is not for real studies.

Terms are in the [glossary](glossary.md), and every known limit is in
[`limitations.md`](limitations.md).
