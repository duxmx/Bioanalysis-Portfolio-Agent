# M0: Foundation - Results

Written after the work, before the pull request. The analysis step: compare
what happened with what was planned.

## Outcome

| Requirement | Met? | Evidence (test, file, CI run) |
|---|---|---|
| M0-REQ-01a | yes | `test_package.py::test_version_is_a_three_part_string` |
| M0-REQ-01b | yes | `test_cli.py::test_version_flag_reports_the_package_version`, `::test_command_and_module_report_the_same_version`, CI `install` job |
| M0-REQ-01c | yes | `test_cli.py::test_no_arguments_prints_usage_and_fails`, `::test_help_exits_zero` |
| M0-REQ-01d | yes | `test_cli.py::test_unknown_subcommand_names_it_without_a_traceback`, `::test_no_subcommand_is_registered_twice` |
| M0-REQ-02a | yes | CI `test` job installs only `requirements-dev.txt`; 29 tests pass on 3.11 and 3.13 |
| M0-REQ-02b | yes | `test_project.py::test_ruff_is_pinned_exactly` (`ruff==0.17.7`) |
| M0-REQ-02c | yes | `test_project.py::test_the_ruff_rule_set_is_listed_explicitly` |
| M0-REQ-02d | yes | CI `lint` job |
| M0-REQ-03a | yes | `test_project.py::test_ci_runs_on_every_push` |
| M0-REQ-03b | yes | `test_project.py::test_ci_defines_no_secrets` |
| M0-REQ-03c | yes | `test_project.py::test_ci_tests_the_supported_python_versions`, `::test_the_oldest_supported_version_matches_pyproject` |
| M0-REQ-03d | yes | `--cov-report=term-missing` in `addopts`; coverage printed in both `test` jobs |
| M0-REQ-03e | yes | the four `test_project.py` CI tests above |
| M0-REQ-04a | yes | `docs/adr/0001-*.md` to `0009-*.md`; `test_project.py::test_every_adr_records_what_enforces_it` (parametrized over all nine), `::test_the_invariants_are_numbered_without_gaps` |
| M0-REQ-04b | yes | `docs/traceability.md`; 14 of 15 capabilities `planned`, CAP-15 `partial` |
| M0-REQ-04c | yes | `test_project.py::test_every_cited_adr_exists` |
| M0-REQ-05a | yes | `README.md` non-goals; `test_project.py::test_the_readme_states_every_non_goal` |
| M0-REQ-05b | yes | `README.md` "Credit" section |
| M0-REQ-05c | yes | `test_project.py::test_no_tracked_document_names_an_employer` |
| M0-REQ-05d | yes | `README.md` milestone table: M0 built, M1 to M8 not started |
| M0-REQ-06a | yes | `CONTRIBUTING.md` |
| M0-REQ-06b | yes | `.github/pull_request_template.md` |
| M0-REQ-06c | yes | `specs/_templates/` (four documents) |
| M0-REQ-06d | yes (added mid-milestone) | `CLAUDE.md`; `test_project.py::test_the_assistant_instructions_are_tracked_and_hold_no_credential` |

**CI:** run 51382735479 on `feat/m0-foundation`, all four jobs green (`lint`,
`test (3.11)`, `test (3.13)`, `install`).

## Where the plan changed, and why

**1. `CLAUDE.md` is tracked, not ignored (M0-REQ-06d added).** The plan
mirrored Countersign and kept the assistant's instructions on one machine,
with `CONTRIBUTING.md` as the only public ruleset. That was reversed during
the milestone, on the author's instruction, with the condition that the file
hold nothing secret.

The reasoning is better than the original: much of this project is built with
an agentic coding assistant, so the instructions it is given are part of the
engineering method a reviewer is being asked to judge. Keeping them private
would document a process while concealing how it is executed. Publishing the
file also turns "holds no credential" from a habit into a requirement, which
is why it arrived with a test rather than just an edit to `.gitignore`.

The spec was amended rather than bypassed, which is what `specs/README.md`
permits before a milestone merges.

**2. `pytest-cov>=8.0.0` does not exist.** Planned from memory; the newest
release is 7.1.0. Corrected to `>=7.1.0` on first install. A small thing, and
a useful reminder that a version asserted from memory is not a version
checked.

**3. A third CI job, `install`, was not in the plan.** The plan set
`pythonpath = ["src"]` so the suite runs from a clean clone with no editable
install (M0-REQ-02a). That is a good property and it has a consequence the
plan missed: the console script is then the one path the suite cannot
exercise, because nothing in `pytest` ever goes through the installed
distribution's entry point. The `install` job closes that hole in seven
seconds.

**4. US spelling, after review.** The documents were written in British
spelling and switched across the repository on review: the audience is a US
team. The rule is now in `CLAUDE.md` and `CONTRIBUTING.md`, with
`BRITISH_SPELLINGS` in `tests/test_project.py` as the authoritative list, so
it holds through the seven milestones of documents still to be written rather
than relying on care.

It hit the same self-reference as the citation check: a rule that spelled out
the forms it bans tripped its own test. The prose now lists only the US forms
and points at the test, which also leaves the mapping in one place instead of
three.

**5. The action versions were checked, not assumed.** The workflow was first
written with `actions/checkout@v5` and `actions/setup-python@v6` from memory.
A web search returned only third-party mirrors and could not settle it;
`git ls-remote --tags` showed both are at v7. The lesson generalizes to M1,
where the Workfront field names have to come from Adobe's documentation rather
than from a plausible guess.

## What was learned

**The repository-invariant tests paid for themselves on their first run.**
`test_project.py` was written to stop slow rot, and it caught two live defects
immediately:

- `specs/README.md` cited, as an example of the ID format, a decision record
  that had never been written. The project's first act was to publish a broken
  citation inside the document that explains how citations work.
- `specs/m0-foundation/design.md` carried application framing of the kind
  M0-REQ-05c exists to keep out of tracked files.

Neither would have been caught by review; both were caught by a test that took
ten minutes to write. That is the argument for `test_every_cited_adr_exists` in
one example, and it matters more as `docs/` grows through M8.

Both checks then caught this document, which originally quoted the two defects
verbatim: a broken citation reproduced is still a broken citation to a grep,
and the phrase named is still the phrase. The fix was to describe each defect
rather than reproduce it, which reads better anyway. Worth knowing for the
later milestones: a test strict enough to be useful will also constrain the
prose written about it, and the right response is to adjust the prose, not to
exempt the file.

**Writing the decision records first changed what the requirements say.**
Drafting ADR-0001 forced the distinction between what `readOnlyHint` actually
is (a hint a server declares about itself, which a lying tool would be
believed on) and what `mode=ro` is (a refusal in the driver). Having written
that down, M5's "no tool is writable" test is obviously necessary *and
obviously insufficient*, and the requirement for M3's connection is settled
before anyone writes a query. Had the record been written after M3, it would
have described whichever connection happened to get built.

**The empty `requirements.txt` is doing work.** Listing the expected
dependencies as comments, each to arrive in the commit that first imports it,
makes the dependency list readable as a history of what the project actually
needed. It also makes an unjustified dependency visible: anything added
without a milestone behind it stands out.

## Known gaps carried forward

- **The subcommand registry is empty and its dispatch is untested.** `main`'s
  branch for a chosen subcommand (`cli.py`, the `chosen`/`run` lines) cannot
  execute while `SUBCOMMANDS` is empty, so it shows as uncovered. M2 registers
  `standardize` and is the first milestone that exercises it. The alternative
  was a fake subcommand registered only for tests, which would mean shipping a
  test fixture in the production command surface.
- **No dependency lock file.** `requirements.txt` gives ranges and nothing
  pins transitive dependencies. A hashed lock is worth adding once the
  dependency set stops moving, which is after M6 at the earliest.
- **No coverage threshold,** by decision rather than omission
  (`design.md`). If coverage becomes something to argue about, a threshold is
  a later decision with its own record.
- **Enforcement of the workflow is by review, not automation** (ADR-0009's own
  known gap). Nothing checks that a commit on a feature branch carries a
  `Refs:` footer, or that a plan was pushed before its code.
- **M0-REQ-05c is only partly testable.** The test greps for application
  framing it knows to look for. "Names no company" is ultimately a review
  property, not a grep.
- **Specs from M1 on are deliberately shorter.** M0's plan and analysis ran
  to roughly 2,300 lines across specs and documents, which is more than the
  code it frames. `CLAUDE.md` now carries a "keep the specs lean" rule:
  requirements and the tests that check them, with project-wide reasoning in
  a decision record rather than restated per spec.
- **Open question deferred to M6:** whether the Agent SDK belongs in
  `requirements.txt` or a separate optional file, as Countersign did. There is
  no concrete answer until the dependency exists.
