# M5: MCP server - Results

- **Status:** Done
- **Capabilities:** CAP-09 (tools), CAP-12 (server; the assistant is M6)

## Outcome

S = `test_mcp_server.py`, C = `test_mcp_stdio.py`.

| Requirement | Met | Evidence |
|---|---|---|
| M5-REQ-01a | yes | S `test_the_tools_are_the_questions_and_nothing_else` |
| M5-REQ-01b | yes | S `test_a_tool_returns_what_the_question_returns`, `test_every_filter_reaches_the_question` |
| M5-REQ-01c | yes | S `test_every_tool_and_argument_is_described` |
| M5-REQ-02a | yes | S `test_every_registered_tool_is_read_only` |
| M5-REQ-02b | yes | S `test_a_tool_that_tried_to_write_would_fail`, `test_a_reload_is_seen_by_the_next_call` |
| M5-REQ-02c | yes | S `test_calling_every_tool_leaves_the_store_unchanged` |
| M5-REQ-03a | yes | S `test_an_unknown_argument_is_refused_and_not_ignored` |
| M5-REQ-03b | yes | S `test_a_question_asked_wrongly_says_what_would_work` |
| M5-REQ-03c | yes | S `test_an_unexpected_failure_is_reported_without_its_detail` |
| M5-REQ-04a | yes | S `test_the_server_tells_a_model_that_results_are_data` |
| M5-REQ-04b | yes | S `test_the_planted_note_comes_back_as_untrusted_text` |
| M5-REQ-05a | yes | C `test_the_server_speaks_mcp_over_stdio` |
| M5-REQ-05b | yes | C `test_a_store_with_nothing_in_it_is_refused_at_the_start` |

325 tests pass, 98 per cent coverage. Six deliberate mistakes were put into the
server one at a time (a missing annotation, a writable connection, a filter not
passed on, unknown arguments accepted, an extra tool, the data rule removed) and
each failed a test.

## Where the plan changed

It did not. The SDK's handling of unknown arguments was found before the plan was
written, by calling a tool with a misspelled filter.

## Known gaps

- No live model has been run against the server. The recorded run is M7.
- Calls from a host other than the M6 assistant will not be logged.
- An unfiltered `forecast_slip` returns about 37,000 characters. M6 will show
  whether that matters in practice.
