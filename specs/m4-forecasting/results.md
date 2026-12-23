# M4: Forecasting - Results

## Outcome

Tests are in `test_forecast_model.py` (M), `test_forecast_slip.py` (F) and
`test_forecast_backtest.py` (B).

| Requirement | Met? | Evidence |
|---|---|---|
| M4-REQ-01a | yes | M `test_the_two_effects_are_recovered_separately`, `test_an_unseen_pair_uses_both_of_its_effects` |
| M4-REQ-01b | yes | M `test_an_effect_with_few_examples_is_pulled_toward_none`, `test_an_unknown_cro_has_no_effect` |
| M4-REQ-02a | yes | M `test_ignoring_unfinished_work_makes_slips_look_shorter`, `test_only_finished_work_and_work_under_way_are_learned_from` |
| M4-REQ-02b | yes | F `test_stopped_studies_teach_nothing_and_get_no_forecast`, `test_studies_on_hold_are_forecast_and_marked` |
| M4-REQ-03a | yes | F `test_every_open_milestone_is_forecast_or_explained`, `test_a_milestone_already_overdue_is_certain_to_be_late` |
| M4-REQ-03b | yes | F `test_a_late_milestone_delays_the_ones_after_it`, B `test_no_forecast_is_for_a_date_already_past` |
| M4-REQ-03c | yes | F `test_a_forecast_shows_what_it_rests_on` |
| M4-REQ-03d | yes | F `test_a_milestone_that_cannot_be_forecast_says_why` and the two after it |
| M4-REQ-04a | yes | B `test_changing_everything_after_a_cutoff_changes_no_forecast` |
| M4-REQ-04b | yes | B `test_every_method_is_scored_on_the_same_milestones`, `test_the_score_matches_one_worked_by_hand` |
| M4-REQ-04c | yes | B `test_unfinished_milestones_are_reported` |
| M4-REQ-04d | yes | B `test_the_document_records_exactly_what_the_backtest_prints` |

277 tests pass, 98 per cent coverage.

## What the backtest found

| | Plan | Model, finished work only | Model |
|---|---|---|---|
| Mean error, days | 5.8 | 5.6 | 6.1 |
| Error with unfinished, at least | 19.0 | 18.6 | 18.3 |

**The model does not beat the plan on dates.** It does remove the plan's bias,
and its chance of being late scores 0.177 against 0.241 for the overall share.
The constants were fixed in the plan and not changed after this was seen.

## Where the plan changed, and why

**1. `forecast_slip` lives in `query/`,** beside the other questions, because
the two packages would otherwise import each other.

## Known gaps

The full list is in `docs/forecasting.md`. The two that matter most:

- **Very late work is forecast to finish soon.** The model has no notion of
  stalled work. A distribution with a heavier tail might, and choosing one now
  would be fitting it to this backtest. It needs new data to judge.
- **Forecasts for milestones not yet started are untested,** because their
  plans would reveal the answer.
