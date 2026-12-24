# M7: Evaluation and V1 - Results

- **Status:** Done, except the `v1.0.0` tag, which follows the merge
- **Capabilities:** CAP-05, CAP-06, CAP-09, CAP-10

## Outcome

S = `test_evaluation_scoring.py`, R = `test_evaluation_run.py`.

| Requirement | Met | Evidence |
|---|---|---|
| M7-REQ-01 | yes | `evaluation/questions.json`, `evaluation/development.json`, S |
| M7-REQ-02a | yes | commit `0cc8d19`, before the first answer |
| M7-REQ-02b, c | yes | S |
| M7-REQ-03a | yes | R `test_a_model_that_reads_the_tools_right_scores_full_marks`, `test_a_model_that_is_always_wrong_scores_nothing` |
| M7-REQ-03b | yes | R `test_a_run_that_breaks_goes_on_where_it_stopped`, `test_an_interrupted_question_is_kept`, `test_the_test_set_is_only_for_the_two_models_and_one_setup` |
| M7-REQ-03c | yes | R `test_a_run_stops_before_it_could_pass_its_total` |
| M7-REQ-03d | yes | every line of `evaluation/runs/` |
| M7-REQ-04a | yes | `evaluation/runs/`: Haiku 5.5 41 of 45, Sonnet 5.6 44 of 45, one setup |
| M7-REQ-04b | yes | `docs/evaluation.md` |
| M7-REQ-05a | yes | `docs/validation-v1.md` |
| M7-REQ-05b | yes | `docs/sample-brief.md` |
| M7-REQ-05c | after the merge | the version is set to 1.0.0 |

The live runs cost about 0.91 USD together, by the SDK's estimate.

## Where the plan changed

- **The prompt changed once,** in three places, after the first development run and
  before the test set.
- **An attempt that did not count was shown as a wrong answer.** The first one had no
  credit on the account. It is now shown as not counted, with the reason.

## Known gaps

- T08 is badly written, and both models lose a point to it. The rules were fixed, so it
  was not corrected.
- The author has read Haiku's answers that a person should read, and agreed with the
  scores. Sonnet's have been read only by the coding assistant that helped to build the
  project.
- Haiku 5.5 is the default model and answered two of three questions on other subjects.
  The prompt was not changed for it, because those are test questions.
- One run of each model, by the author of the questions, on synthetic data.
- The setup's fingerprint covers comments in the tools' files, so it has to be computed at
  the frozen commit.
