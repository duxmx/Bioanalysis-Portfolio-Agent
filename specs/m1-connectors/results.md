# M1: Connectors and synthetic data - Results

## Outcome

| Requirement | Met? | Evidence |
|---|---|---|
| M1-REQ-01a | yes | `test_connector_contract.py::test_the_portfolio_returns_projects_and_tasks`, `::test_the_tracker_returns_sample_records` |
| M1-REQ-01b | yes | both protocols parametrized through harnesses in `test_connector_contract.py` |
| M1-REQ-01c | yes | `test_generator.py::test_the_mocks_parse_every_committed_record`; no network in any test |
| M1-REQ-01d | yes | `::test_an_unparseable_project_is_rejected_with_a_reason`, `::test_an_unexpected_field_is_rejected_rather_than_ignored`, `::test_an_unparseable_sample_record_is_rejected_with_a_reason` |
| M1-REQ-02a | yes | `::test_every_project_uses_the_verified_workfront_fields` |
| M1-REQ-02b | yes | `::test_statuses_are_verified_codes` |
| M1-REQ-02c | yes | `::test_custom_fields_use_de_prefixed_keys` |
| M1-REQ-02d | yes | the same two tests read `VERIFIED_*` constants mirroring `docs/workfront-shape.md` |
| M1-REQ-03a | yes | `test_generator.py::test_the_dataset_has_the_planned_shape`, `::test_every_status_appears_in_the_portfolio`, `::test_there_are_overdue_milestones_to_find` |
| M1-REQ-03b | yes | `::test_completed_history_carries_the_slip_signal` |
| M1-REQ-03c | yes | `::test_regenerating_reproduces_the_committed_fixtures`, `::test_two_runs_of_the_generator_agree`, `::test_writing_fixtures_elsewhere_produces_the_same_bytes`, plus `bpa generate --check` |
| M1-REQ-03d | yes | `::test_no_real_organization_appears` |
| M1-REQ-04a to 04f | yes | one test per case in `test_generator.py`, each asserting its `PLANTED_CASES` entry |
| M1-REQ-05a | yes | `::test_the_tracker_uses_its_own_shape`, `::test_sample_counts_never_exceed_what_was_expected` |
| M1-REQ-05b | yes | `::test_some_studies_have_no_sample_record`, `::test_some_sample_records_name_an_unknown_study`, `::test_study_refs_need_normalizing_before_they_join` |
| M1-REQ-05c | yes | `::test_the_tracker_uses_its_own_shape` asserts no Workfront code appears |

66 tests pass, 96 per cent coverage. CI green on `d274a97`.

## Where the plan changed, and why

**1. The status mix had to be stated, not derived.** The generator first
decided each study's status from its dates: finished if the plan plus the
CRO's usual slip completed before `AS_OF`. That produced 34 complete studies
out of 41, six running, one dead, and **no planning or on-hold studies at
all**. Every M3 filter and several M7 questions ("which PK studies at Northbay
are on hold?") would have had nothing to match.

Fixed by `STATUS_MIX`, which deals out an exact distribution and then chooses
each study's start date to fit its status, rather than the reverse.
`OVERDUE_CURRENT` additionally makes five running studies late, because
`overdue_milestones` is a tool in M3 and a forecasting input in M4. The
dataset's shape is a requirement, so it is now written as one and tested by
`test_every_status_appears_in_the_portfolio`.

This is the kind of defect that is cheap now and expensive in M7: the gold
answers are computed from the fixtures, so a question with no matching data
would have looked like a scoring bug rather than a data bug.

**2. The wrong-field test was wrong before the data was.** The first version
looked for a project whose `plannedStartDate` was in the future with no
planned end. It failed, and the data was right: planting the defect on a
running study put the misplaced date in the past. A future date is not
evidence of anything, since planning studies legitimately start later. The
test now detects what M2 will have to detect: a study claiming to start
*after its own milestones were due to finish*, which cannot be true.

**3. `bpa generate --check` was not planned.** The regeneration test needed a
comparison function; exposing it as a flag costs nothing and means the check a
contributor runs is the check CI runs.

**4. The CLI needed a two-pass parse.** M0 built the lazy subcommand registry
but never ran it, so its dispatch was untested, as M0's results said. With a
real subcommand it broke twice: the top-level parser rejected `--check` before
dispatch, and the placeholder subparser answered `generate --help` with its own
flagless help. Fixed with `parse_known_args` for the first pass and
`add_help=False` on the placeholders. M0's known gap was accurate, and this is
it closing.

**5. Four CRO names were replaced on review.** They were invented without
checking them, and each turned out to match or nearly match a real
organization. All eight were then searched, the four replaced, and
`test_no_real_organization_appears` now rejects the old ones. Names only: the
random draws, and so every date and status, are unchanged.

## What was learned

**Verifying the Workfront shape changed one name and confirmed the rest.**
Every field name in the brief was correct. The status codes were correct and
incomplete: `REQ`, `APR`, `REJ` and `IDA` also exist, set by Adobe during
project-request approval. One correction: a program's object code is `PRGM`,
not `PROG`. Finding that took reading the metadata endpoint the API Explorer
itself calls, because Adobe's documentation pages do not publish field lists
and three object-page URLs return 404.

The honest result is the split recorded in `docs/workfront-shape.md`: the
custom-field response shape (`parameterValues` with `DE:`-prefixed keys) could
not be confirmed and is marked as this project's assumption. It is confined to
one model and the connector, so a real response proving it wrong would change
neither the canonical schema nor anything downstream.

**Adapting Countersign surfaced a real design point.** Its `OutcomeUnknown`
exists for a call that changes something and fails without saying whether the
change landed. Copying it would have been harmless and meaningless. Leaving it
out, with a line in the docstring saying why, turns the read-only rule into
something visible in the error model rather than only in an ADR. The same went
for the protocols: Countersign's carry reads and writes, and these carry only
a fetch, which makes `test_neither_source_can_write` a check on the interface
rather than on good behavior.

## Known gaps carried forward

- **One implementation per protocol.** The contract tests are parametrized
  over a single backend each. That is the point (a live connector would
  inherit them) but it means the contract is currently only as strong as the
  mock, and nothing has yet proved it describes real Workfront behavior.
- **The custom-field shape is unverified**, as above. Recorded in the README
  and in `docs/workfront-shape.md` rather than left implicit.
- **The mocks model shape, not network behavior.** No authentication, paging,
  rate limiting or partial failure. Countersign's `http.py` retry helper was
  deliberately not adapted, since nothing here makes a network call; a live
  connector would need it and the documented 2,000-result limit means it would
  need paging too.
- **The slip signal is synthetic and generous.** `test_completed_history_carries_the_slip_signal`
  proves the signal exists, which is a statement about the generator, not
  about forecasting being easy on real data. M4 reports its backtest honestly
  either way, and `docs/forecasting.md` will say the result is a result on
  this dataset.
- **`AS_OF` is a fixed date, not the clock.** Every "overdue" and "running"
  judgment is relative to 2026-12-01. Deliberate, so the fixtures and gold
  answers do not drift, but it means the data ages: run in 2028, the portfolio
  is a snapshot of a past December. M3's query functions take an `as_of`
  argument for the same reason.
