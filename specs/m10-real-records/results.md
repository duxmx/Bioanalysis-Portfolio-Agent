# M10: Forecasts on real records - Results

- **Status:** Done
- **Capabilities:** CAP-04

## Outcome

**The forecaster's dates were worse than the plan's on real trials:** on trials that
finished, 472 days wrong on average against 253, a difference of 220 (95% interval 188 to 251).
Its chance of being late beat a flat guess, 0.176 against 0.251, but not a simple rule based on
how near the planned date is. The full result is in
[`docs/forecasting.md`](../../docs/forecasting.md#real-trials).

T = `tests/test_forecast_trials.py`.

| Requirement | Met | Evidence |
|---|---|---|
| M10-REQ-01a | yes, with a corrected date | T `test_the_plan_is_never_replaced_by_a_later_one`, `test_nothing_after_the_cutoff_is_used` |
| M10-REQ-01b, c | yes | T `test_who_is_in_is_decided_from_the_2022_record`; counts in `evaluation/trials/README.md` and `docs/forecasting.md` |
| M10-REQ-01d | yes | T `test_the_extract_has_only_the_allowed_columns_and_no_names`, `test_the_description_credits_its_sources_and_says_it_is_frozen` |
| M10-REQ-02a | yes | The rules, the code and the correction below were pushed before the first request for outcomes |
| M10-REQ-02b | yes | `forecast/model.py` is not changed on this branch |
| M10-REQ-02c, e | yes | T `test_the_usual_delay_is_the_median_of_what_had_finished`, `test_how_a_trial_stands`, `test_unknown_trials_are_counted_apart_and_then_as_late` |
| M10-REQ-02d | yes | One run, reported as it came out |
| M10-REQ-03a, b | yes | `docs/forecasting.md`, `README.md`, `docs/limitations.md`, `docs/for-scientists.md`, `docs/validation-v1.md` |
| M10-REQ-03c | yes | `scripts/backtest_trials.py`, about four minutes; the CI job `backtest on real trials` compares it with the document |
| M10-REQ-04 | yes | `forecast/trials_after.py`; T `test_the_later_checks_score_the_same_forecasts_as_the_result`, `test_a_trial_still_running_counts_as_not_finished_by_its_date`, `test_two_equal_rankings_have_no_difference` |

## Where the plan changed

- **The plans are of November 2022, not October 2023.** The design took the date the file was
  uploaded for the date it was made. The latest update in it is of 2022-11-03. This was found when
  the trials were selected, and corrected and pushed before any outcome was fetched. No rule
  changed.
- **Checks were added after the result,** at the author's review: a simple rule for lateness, the
  error by cutoff, and how many trials had finished by the date given. They are labeled as such
  in the document, and the result is unchanged.

## Known gaps

- The plan error was computed again with separate code and agreed. The model's was not.
- The explanation of why the dates were too late came after the result and was not tested.
- Fetching was tried once and has no automated test.
- The registry's terms page could not be read by a script, so its terms were not checked
  word for word.
