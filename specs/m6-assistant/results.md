# M6: Assistant - Results

- **Status:** Done
- **Capabilities:** CAP-06, CAP-08, CAP-12, and CAP-09 and CAP-10 in part

## Outcome

A = `test_assistant.py`, L = `test_db_query_log.py`, F = `test_forecast_slip.py`,
D = a check in `scripts/assistant_dry_check.py`, run by hand on 2026-12-24 with
`claude-agent-sdk` 0.2.204, all 18 passing in both environments.

| Requirement | Met | Evidence |
|---|---|---|
| M6-REQ-01a | yes | `test_query_oversight.py::test_a_date_before_the_data_is_refused` |
| M6-REQ-01b | yes | F `test_filters_that_do_not_belong_together_are_an_error`, `test_query_studies.py::test_a_study_and_a_cro_that_do_not_match_are_an_error` |
| M6-REQ-01c | yes | F `test_the_list_is_short_by_default_and_says_so`, `test_a_list_exactly_at_the_limit_is_whole` |
| M6-REQ-01d | yes | F `test_work_already_late_can_be_left_out` |
| M6-REQ-02a | yes | A `test_the_session_gets_our_tools_and_nothing_from_the_machine`, `test_nothing_is_asked_when_the_tools_are_wrong`, D |
| M6-REQ-02b | yes | A `test_the_session_runs_in_empty_folders`, D |
| M6-REQ-02c | yes | A `test_browser_control_is_switched_off_three_ways`, D |
| M6-REQ-02d | yes | A `test_any_other_tool_is_refused_before_it_runs`, D, with a harmless tool of the script's own |
| M6-REQ-02e | yes | A `test_nothing_is_asked_when_the_tools_are_wrong`, `test_the_session_that_checks_the_tools_never_reaches_the_model`, `test_tools_that_change_after_the_check_end_the_session`, D |
| M6-REQ-03a | yes | A `test_a_question_is_bounded_by_default`, `test_a_limit_cannot_be_switched_off`, `test_a_session_that_hangs_is_ended_and_logged`, D |
| M6-REQ-03b | yes | D "the length limit is sent" |
| M6-REQ-03c | yes | A `test_a_question_that_hits_a_limit_is_not_answered`, `test_an_incomplete_answer_is_said_to_be_one` |
| M6-REQ-04a | yes | A `test_every_call_is_logged_whether_or_not_it_worked`, `test_a_question_that_breaks_is_logged_with_what_it_had_done`, D |
| M6-REQ-04b | yes | the same, and `test_mcp_server.py::test_a_question_asked_wrongly_says_what_would_work` |
| M6-REQ-04c | yes | L `test_an_entry_cannot_be_changed_removed_or_replaced` |
| M6-REQ-04d | yes | L `test_the_log_connection_can_do_nothing_but_append` |
| M6-REQ-04e | yes | L `test_a_log_that_cannot_be_written_is_refused_at_the_start`, A `test_nothing_starts_when_something_is_missing` |
| M6-REQ-05a | yes | A `test_questions_can_be_asked_in_turn`, `test_a_follow_up_resumes_and_is_charged_for_itself`, D |
| M6-REQ-05b | yes | A `test_the_brief_is_a_question_like_any_other` |
| M6-REQ-05c | yes | A `test_nothing_starts_when_something_is_missing`, `test_nothing_else_imports_the_sdk` |
| M6-REQ-06a | yes | A `test_the_prompt_states_the_rules`: that it states them, not that a model follows them |
| M6-REQ-07a | yes | `tests/test_assistant.py` |
| M6-REQ-07b | yes | D |

392 tests pass, 98 per cent coverage. Six deliberate mistakes (a built-in tool
allowed, the key given to the server, no entry for a broken question, a follow-up
charged for the session, an unrestricted log connection, a missing no-replace
trigger) each failed a test.

## Where the plan changed

- **Review found browser tools in the session.** The options did not cover them and
  the dry check did not notice. ADR-0011 has the finding and what was done. Ending
  the session when its tools are wrong was not enough by itself: while the SDK shut
  down, the scripted API still received several requests. The tools are therefore
  checked first, in a session that never reaches the model.
- **A time limit was added.** One run of the suite and the dry check together did
  not finish. It could not be reproduced, including with the same combination, and
  the cause is not known. It showed that nothing would end a session that hangs, so
  each question now stops after 5 minutes, and a stuck test prints where it is.

## Known gaps

- No live model has been run, so there is no sample brief and no evidence that a
  model follows the prompt. Both are M7.
- The dry check is run by hand and not in CI.
- The first request holds about 10,000 characters of prompt and tool descriptions,
  and an unfiltered `forecast_slip` about 8,400, down from 37,000.
