# Public trial records, for one more test

`trials.csv` has 9898 clinical trials: when each was planned to reach its primary
completion **as of November 2022**, and what the registry said about it on 2026-12-24. It is used
by `scripts/backtest_fresh_trials.py` and by nothing else (ADR-0015).

**It is a frozen copy and is not kept current.** For anything about a trial, look it up at
[ClinicalTrials.gov](https://clinicaltrials.gov). The dates here may be out of date, and this
is not a source for medical decisions.

## Sources

| What | From | Data as of | Processed |
|---|---|---|---|
| The plan | the AACT database of the Clinical Trials Transformation Initiative (CTTI), made from ClinicalTrials.gov; archived by Panagiotis Nikolaos Lalagkas at <https://doi.org/10.5281/zenodo.10058991> under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 2022-11-03 | 2026-12-24 |
| The outcome | ClinicalTrials.gov, U.S. National Library of Medicine, through its public interface (version 2.0.5) | 2026-12-22 | 2026-12-24 |

Neither the National Library of Medicine, CTTI nor the archiver has reviewed or endorsed this
extract or what is done with it.

## Columns

| Column | What it is | From |
|---|---|---|
| `number` | registry number | plan |
| `sponsor` | a number standing for the lead sponsor | plan, changed |
| `phase` | phase | plan |
| `start` | start date | plan |
| `planned_end` | anticipated primary completion date, as of November 2022 | plan |
| `status` | overall status now | outcome |
| `end` | primary completion date now | outcome |
| `end_is_actual` | 1 if that date is marked as actual | outcome |

## What was changed

- Only some trials were kept: 9898 of 432597. The rest were left out for the first of
  these reasons that applied:

  - not an interventional trial in phase 1 to 3: 285880
  - sponsor classed as industry: 67542
  - not open: 62864
  - anticipated completion date already passed: 2977
  - no anticipated completion date: 1738
  - not updated in the 12 months before: 1611
  - not started, or no start date: 87

- Only the columns above were kept.
- Each lead sponsor, by its exact name, was replaced by a number. No name is kept.
- A date given only as a month became the last day of that month.
- Columns were renamed, and the two sources joined on the registry number. 10 of the
  trials had no record under their number any more, and have no status.
