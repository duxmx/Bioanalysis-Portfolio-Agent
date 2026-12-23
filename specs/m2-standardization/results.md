# M2: Standardization and store - Results

## Outcome

Tests are in `test_db_schema.py` (S), `test_db_audit.py` (A),
`test_standardize_mapping.py` (M), `test_standardize_pipeline.py` (P),
`test_generator.py` (G) and `test_cli.py` (C).

| Requirement | Met? | Evidence |
|---|---|---|
| M2-REQ-01a | yes | S `test_an_empty_database_gets_the_current_schema`, `test_migrating_twice_changes_nothing` |
| M2-REQ-01b | yes | S `test_a_newer_schema_is_refused`, `test_a_failed_migration_leaves_the_previous_version` |
| M2-REQ-01c | yes | S `test_foreign_keys_are_enforced`; the CI `install` job loads a store from an installed package |
| M2-REQ-02a | yes | M `test_the_alias_table_covers_every_known_spelling`, P `test_three_spellings_of_one_cro_resolve_to_one_id` |
| M2-REQ-02b | yes | M `test_a_near_miss_is_not_matched`, P `test_an_unknown_cro_is_left_unset_with_its_raw_value_kept` |
| M2-REQ-02c | yes | M `test_codes_with_no_agreed_meaning_are_not_mapped`, P `test_one_defect_gives_one_issue` |
| M2-REQ-03a | yes | P `test_a_complete_study_with_no_end_date_is_an_issue` |
| M2-REQ-03b | yes | P `test_a_misplaced_date_is_unset_and_not_moved` |
| M2-REQ-03c | yes | P `test_every_planted_case_is_reported_and_nothing_else_is`, `test_one_defect_gives_one_issue` |
| M2-REQ-04a | yes | P `test_a_duplicate_study_keeps_the_record_with_milestones`, `test_equal_duplicates_keep_the_lower_id_whatever_the_order` |
| M2-REQ-05a | yes | M `test_formatting_does_not_change_a_study_id`, `test_anything_else_is_not_made_into_a_study_id` |
| M2-REQ-05b | yes | P `test_untidy_refs_join_and_mismatches_are_reported` |
| M2-REQ-06a | yes | P `test_every_row_traces_to_the_record_as_it_arrived`, `test_a_rejected_record_is_stored_and_reported` |
| M2-REQ-06b | yes | P `test_a_load_is_audited_once_per_snapshot`, `test_a_load_that_fails_leaves_nothing_behind` |
| M2-REQ-06c | yes | A `test_an_entry_cannot_be_changed_or_removed`, `test_an_entry_cannot_be_replaced` |
| M2-REQ-06d | yes | P `test_loading_again_adds_a_snapshot_and_the_views_show_the_newest` |
| M2-REQ-07a | yes | C `test_standardize_loads_the_store_and_says_what_it_could_not_map` |
| M2-REQ-07b | yes | P `test_the_standards_document_covers_every_problem_and_its_count` |
| M2-REQ-08a | yes | G, the two tests citing M2-REQ-08a |

140 tests pass, 97 per cent coverage. The fixtures load as 40 studies, 194
milestones and 37 sample counts, with 13 issues: every planted defect that
should be reported, and nothing else.

## Where the plan changed, and why

**1. The M1 fixtures contained impossible history (BUG-001).** Six milestones
were completed and eleven shipments sent after `AS_OF`, some studies that had
not started had milestones under way, and completed studies ended up to months
after their last milestone. On-time rates and the M4 backtest would have been
measured on it. Fixed first, in its own commit, drawing nothing at random so
the rest of the dataset did not move.

**2. ADR-0006 contradicted ADR-0005.** Its context said a date typed into the
wrong field "moves to the right one". Choosing the right one is a guess. The
sentence now says the date is left out. The decision itself is unchanged, so
this is an edit and not a superseding record.

**3. A repeated milestone ID has its own problem type.** It was first reported
as `study_not_loaded`, which would have sent a reader to the wrong record.

**4. The standards document is tested against the code.** Its table lists every
problem type with its count in the fixtures, and a test compares both.

**5. The audit log could be overwritten (found in review).** `INSERT OR
REPLACE` removes the old row without firing the delete trigger, so an entry
could be replaced under its own ID. Inherited from Countersign with the two
triggers copied from it. A third trigger refuses an ID already in the log.

**6. ADR-0006 described two columns wrongly (found in review).** Unknown CRO
spellings go to `quality_issues`, not `cro_aliases`, and milestones keep the
source's identifier as `milestone_id`, not `source_id`.

## Known gaps

- **Tested on synthetic mess only.** The alias table covers the spellings the
  generator produces. Real data would report far more at first.
- **`CPA`, `CPI`, `REQ`, `APR`, `REJ` and `IDA` are unmapped on purpose.** What
  they count as is a decision for the data owners, listed in
  `docs/data-standards.md`.
- **Which duplicate is kept is a rule, not a fact.** The one with more
  milestones may not be the correct one. The other is stored and reported.
- **Snapshots accumulate and are never pruned.** Fine at this size.
- **Nothing reads the store yet,** so the read-only connection (ADR-0001) is
  still unenforced. That is M3.
