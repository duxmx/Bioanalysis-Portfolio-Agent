# M4: Forecasting - Results

## Outcome

Tests are in `test_forecast_model.py` (M), `test_forecast_slip.py` (F) and
`test_forecast_backtest.py` (B).

| Requirement | Met? | Evidence |
|---|---|---|
| M4-REQ-01a | yes | M `test_cro_and_type_effects_are_recovered_separately`, `test_a_cro_slow_at_one_type_only_is_not_called_slow_at_everything` |
| M4-REQ-01b | yes | M `test_an_effect_with_few_examples_is_pulled_toward_none`, `test_a_pair_with_one_example_is_pulled_toward_none`, `test_an_unknown_cro_has_no_effect` |
| M4-REQ-02a | yes | M `test_ignoring_unfinished_work_makes_slips_look_shorter`, `test_only_finished_work_and_work_under_way_are_learned_from` |
| M4-REQ-02b | yes | F `test_stopped_studies_teach_nothing_and_get_no_forecast`, `test_studies_on_hold_are_forecast_and_marked` |
| M4-REQ-03a | yes | F `test_every_open_milestone_is_forecast_or_explained`, `test_a_milestone_already_overdue_is_certain_to_be_late` |
| M4-REQ-03b | yes | F `test_a_late_milestone_delays_the_ones_after_it`, B `test_no_forecast_is_for_a_date_already_past` |
| M4-REQ-03c | yes | F `test_a_forecast_shows_what_it_rests_on` |
| M4-REQ-03d | yes | F `test_a_milestone_that_cannot_be_forecast_says_why` and the two after it |
| M4-REQ-04a | yes | B `test_changing_everything_after_a_cutoff_changes_no_forecast` |
| M4-REQ-04b | yes | B `test_every_method_is_scored_on_the_same_milestones`, `test_the_score_matches_one_worked_by_hand` |
| M4-REQ-04c | yes | B `test_what_was_left_out_is_reported` |
| M4-REQ-04d | yes | B `test_the_document_records_exactly_what_the_backtest_prints`, and the CI `backtest` job for the generated portfolios |
| M4-REQ-04e | yes | B `test_a_milestone_already_due_is_not_scored_on_lateness`, `test_ranking_is_the_chance_a_late_milestone_is_put_first` |
| M4-REQ-04f | yes | B `test_generated_portfolios_are_scored_and_averaged`, `test_generator.py::test_another_seed_or_size_gives_another_portfolio_of_the_same_shape`, the CI `backtest` job |
| M4-REQ-05a | yes | M `test_work_open_longer_than_anything_finished_is_stalled` |
| M4-REQ-05b | yes | F `test_stalled_work_is_named_with_a_reason_and_no_date`, `test_stalled_work_not_yet_due_has_no_chance_of_being_late` |

290 tests pass, 98 per cent coverage.

## What the backtest found

On seeds 5000 to 5029, averaged over 30 portfolios:

| | Plan | Share late so far | First model | Model |
|---|---|---|---|---|
| Error, days, 40 studies | 5.43 | | 5.50 | 4.36 |
| Late score, 40 studies | | 0.242 | 0.239 | 0.228 |
| Ranking, 40 studies | | 0.44 | 0.55 | 0.64 |
| Error, days, 120 studies | 5.53 | | 5.18 | 3.55 |
| Late score, 120 studies | | 0.234 | 0.226 | 0.205 |

A prototype made during the review got 4.15 against 5.14 days, and 0.227 against
0.242. The gain is about the same size. The reason for the difference in days is
not known, because the two were not compared line by line.

## Where the plan changed, and why

**1. The first model did not beat the plan (changed on review).** It could not
represent a CRO that is slow at only one type of work. A pair effect was added
after seeing that, and after looking at how the generator creates delays.
`docs/forecasting.md` gives the order of events and keeps the first result.

**2. Very late work was forecast to finish within days (changed on review).** It
is now reported as stalled, without a date, and no longer distorts the training.

**3. The lateness score counted milestones already overdue (changed on review).**
33 of the 161 scored were due before the cutoff, so their score was free.

**4. `forecast_slip` lives in `query/`,** beside the other questions, because
the two packages would otherwise import each other.

## Known gaps

The full list is in `docs/forecasting.md`. The ones that matter most:

- **The model has the generator's shape.** Unseen seeds rule out luck and tuning,
  not that.
- **Learning from unfinished work adds almost nothing** once stalled work is left
  out. It is kept because it costs nothing and real data may differ.
- **Forecasts for milestones not yet started are untested,** because their
  plans would reveal the answer.
