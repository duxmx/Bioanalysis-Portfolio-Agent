# M11: The two forecast gaps - Results

- **Status:** Done
- **Capabilities:** CAP-04

## Outcome

**Neither gap was closed on real trials.** The full result is in
[`docs/forecasting.md`](../../docs/forecasting.md#a-second-test-on-fresh-trials).

| Gap | By the rule set before | What is claimed |
|---|---|---|
| Dates | passed: the model beat "a year past the plan" by 31 days | **open.** The model did slightly worse than never giving a date, so the bar was too low |
| Chance of being late | failed: 0.738 against 0.737 for the days left | **open** |

On generated portfolios like the product's, its model ranked late work better than the days
left, 0.64 against 0.49.

F = `tests/test_forecast_fresh_trials.py`.

| Requirement | Met | Evidence |
|---|---|---|
| M11-REQ-01a | yes | The rules and the code were pushed before the first request; F `test_nothing_after_the_cutoff_is_used` |
| M11-REQ-01b | yes | `tests/test_forecast_trials.py`, for both extracts |
| M11-REQ-01c | two runs | Both are below |
| M11-REQ-02a | yes | F `test_an_unfinished_trial_counts_in_the_error`, `test_a_method_wins_only_if_the_whole_interval_does` |
| M11-REQ-02b | yes | F `test_a_known_rate_is_found`, `test_a_slow_sponsor_is_likelier_to_be_late` |
| M11-REQ-02c | yes | F `test_the_product_model_and_the_days_left_can_be_compared` |
| M11-REQ-03a, b | yes | `docs/forecasting.md`, `README.md`, `docs/limitations.md`, `docs/for-scientists.md`, `docs/validation-v1.md`, `docs/user-guide.md` |
| M11-REQ-03c | yes | The CI job `backtest_fresh_trials` compares the result with the document |

## The two runs

Trials listed as open in November 2022, and later reported as finished before it, had a negative
time at risk in the finish rate. That could make a sponsor's multiplier negative, and gave chances
above 1. They are now left out of what it learns from. No setting was changed, and the figures of
every other method are the same in both runs.

| Finish rate | First run | Second run |
|---|---|---|
| Error, unfinished trials included | 117 days | 110 days |
| Less a year past the plan | -30.1 (-46.5 to -13.4) | -37.2 (-51.9 to -21.9) |
| Ranking of late trials | 0.655 | 0.738 |
| Less the days left | -0.082 (-0.107 to -0.056), worse | +0.001 (-0.025 to +0.027), not told apart |
| Squared error | over 1 followed by 23 zeros, which is impossible | 0.148 |

The same fix moves the finish rate's ranking on the first extract from 0.754 to 0.741, where the
days left has 0.744. Its lead there came from the defect.

## Where the plan changed

- **The opponent for the dates was replaced twice before any outcome was fetched,** because it was
  too easy. It was still too easy.
- **A check against "never" was added after the result.** It had scored 173 days on the first set,
  against 153 for the model, and was left out of the rules by mistake.

## Known gaps

- Accuracy on real CRO milestones is not known, and no public data was found that would show it.
- Both extracts are used up. A new method needs records from somewhere else.
- The registry's terms page could not be read by a script.
