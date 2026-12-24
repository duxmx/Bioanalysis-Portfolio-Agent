# M8: Web front end - Results

- **Status:** Built. The demo is not online, which waits for the author's approval
- **Capabilities:** CAP-03, CAP-06, CAP-08, CAP-10

## Outcome

W = `test_web.py`, D = `test_web_demo.py`, B = checked in headless Edge on 2026-12-24
with a scripted model.

| Requirement | Met | Evidence |
|---|---|---|
| M8-REQ-01a, c | yes | W `test_the_overview_shows_what_the_query_layer_returns`, `test_what_is_likely_to_be_late_is_open_soon_and_likely` |
| M8-REQ-01b, e | yes | W `test_every_page_opens_without_a_key` |
| M8-REQ-01d | yes | W `test_what_is_not_known_is_said_to_be_unknown` |
| M8-REQ-02a | yes | W `test_a_follow_up_continues_until_a_new_conversation`, `test_reloading_does_not_ask_again`, B |
| M8-REQ-02b | yes | W `test_an_answer_is_shown_with_what_it_rests_on`, `test_an_incomplete_answer_is_said_to_be_one` |
| M8-REQ-02c | yes | W `test_without_a_key_there_is_no_form`, `test_without_the_sdk_the_page_says_how_to_get_it` |
| M8-REQ-02d | yes | W `test_the_server_stops_asking_at_its_total`, `test_one_question_at_a_time` |
| M8-REQ-03a | yes | W `test_the_pages_write_nothing_but_the_log` |
| M8-REQ-03b | yes | W `test_markup_in_the_data_stays_text`, `test_an_answer_cannot_become_a_link_a_picture_or_a_script`, `test_every_response_refuses_scripts` |
| M8-REQ-03c | yes | W `test_the_server_listens_on_this_computer_only`, `test_another_host_name_is_refused` |
| M8-REQ-03d | yes | W `test_a_question_from_another_page_is_not_asked` |
| M8-REQ-04a, c | yes | D `test_every_link_leads_to_a_file`, `test_nothing_private_is_in_the_demo` |
| M8-REQ-04b | yes | D `test_every_recorded_answer_is_there_with_its_score` |
| M8-REQ-04d | waits | for approval |
| M8-REQ-05a | in part | B: a question asked by keyboard only, no page wider than a 360 pixel screen, light and dark looked at |

## Where the plan changed

- **A list of studies and the question log were added.** The first is how a study is
  found. The second was already recorded, and the pages could show it.

## Known gaps

- No live model has been used through the pages. The session behind them is the one that
  was evaluated in M7.
- The browser checks were made by hand in one browser. No screen reader was used.
- A wide table scrolls sideways on a phone.
