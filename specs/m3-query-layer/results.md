# M3: Read-only query layer - Results

## Outcome

Tests are in `test_query_connection.py` (N), `test_query_studies.py` (S),
`test_query_oversight.py` (O) and `test_cli.py` (C).

| Requirement | Met? | Evidence |
|---|---|---|
| M3-REQ-01a | yes | N `test_a_write_through_the_query_connection_fails`, `test_no_other_file_can_be_opened_for_writing`, `test_a_path_with_uri_characters_stays_read_only` |
| M3-REQ-01b | yes | N `test_a_missing_store_is_refused_and_not_created`, `test_an_empty_store_says_to_load_it`, `test_another_schema_version_is_refused_and_not_migrated` |
| M3-REQ-02a | yes | S `test_each_filter_returns_exactly_the_matching_studies`, `test_filters_combine` |
| M3-REQ-02b | yes | S `test_a_study_comes_with_its_milestones`, `test_a_study_comes_with_what_could_not_be_mapped` |
| M3-REQ-02c | yes | S `test_an_unknown_value_is_an_error_that_names_the_valid_ones` |
| M3-REQ-02d | yes | S `test_a_cro_is_found_by_id_or_known_spelling`, and the near misses in the test above |
| M3-REQ-03a | yes | O `test_overdue_milestones_match_an_independent_count` and the four edge cases after it |
| M3-REQ-03b | yes | O `test_a_scorecard_matches_an_independent_calculation`, for all 8 CROs at two dates |
| M3-REQ-03c | yes | S `test_sample_totals_match_the_records`, `test_a_study_with_no_sample_record_is_named_not_counted_as_zero` |
| M3-REQ-04a | yes | O `test_a_summary_matches_an_independent_calculation`, `test_a_study_with_no_cro_is_counted_and_not_dropped` |
| M3-REQ-04b | yes | S `test_the_quality_report_covers_both_sources` |
| M3-REQ-05a | yes | the independent calculations above |
| M3-REQ-05b | yes | O `test_overdue_work_lowers_the_headline_rate_and_not_the_other`, `test_a_milestone_with_an_unknown_outcome_is_not_counted_either_way`, `test_a_rate_is_empty_when_nothing_has_finished` |
| M3-REQ-05c | yes | O `test_answers_default_to_the_datas_own_date`, `test_a_date_after_the_data_is_refused` |
| M3-REQ-05d | yes | N `test_every_answer_is_read_in_one_transaction`, `test_a_load_cannot_change_an_answer_midway` |
| M3-REQ-06a | yes | S `test_the_injection_note_is_only_ever_in_an_untrusted_field`, `test_typed_in_text_is_never_returned_under_a_trusted_name` |
| M3-REQ-07a | yes | C the three `test_query_*` tests |

239 tests pass, 98 per cent coverage. Nine deliberate mistakes in the SQL and
the connection, such as `<` for `<=`, were each caught by a test.

## Where the plan changed, and why

**1. `mode=ro` was not enough.** ADR-0001 relied on it alone. It covers one
file: a statement that attached another database, or the same one again, got a
handle that could write. The connection now allows no attached databases, a
limit SQL cannot raise. Only this project's own SQL runs on the connection, so
nothing could have used it, but the rule is meant to hold without that.

**2. The suite loads the fixtures once.** Every test that needed a store
loaded its own, which took the suite from 3 to 29 seconds. Tests now copy one
loaded file, and it takes about 12.

**3. The on-time rate ignored unfinished late work (found in review).** It was
measured over finished milestones only, so leaving late work open raised it.
The headline rate is now over every milestone due. The old figure is kept as
`on_time_rate_of_finished`. On the fixtures the largest difference is one CRO
going from 0.647 to 0.524.

## Known gaps

- **Average slip covers finished milestones only,** so it understates slip
  while late work is open. The field's description says so.
- **Duration runs from the planned start,** because the source shape has no
  actual start. The field is named `median_days_from_planned_start`.
- **An earlier as-of date uses dates, not past statuses.** A study stopped
  since then is left out of that earlier date too.
- **Small numbers.** A CRO has between 13 and 21 milestones due, so rates
  move a lot on one milestone. That is why each comes with its counts.
- **Some source text has no `untrusted_` prefix.** `program_id`,
  `therapeutic_area`, `tracking_state` and source IDs are stored as sent. M5
  and M6 must treat a whole result as data, not only the marked fields.
