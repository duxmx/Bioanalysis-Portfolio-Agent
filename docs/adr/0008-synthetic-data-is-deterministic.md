# ADR-0008: Synthetic data is deterministic, and never real

- **Status:** Accepted; ADR-0014 allows public trial records in one backtest
- **Date:** 2026-12-23
- **Traces to:** CAP-05, CAP-14

## Context

The evaluation set's gold answers are computed from the fixtures by code
(ADR-0002). That only works if the fixtures do not move. A generator reseeded
per run would change the answer to "which CRO has the lowest on-time rate?"
between two CI runs, and the benchmark would measure noise.

The data also has to be obviously synthetic. Clinical study metadata is the
kind of thing that must not be approximated from memory of real programs, and
a fictional CRO cannot be mistaken for a real company's performance record.

## Decision

One fixed seed produces the whole dataset, and the output is committed as
JSON fixtures rather than generated at test time. A test regenerates from the
seed and asserts the result matches the committed files, so a change to the
generator that moves the data fails loudly instead of silently rewriting
every gold answer.

Every study, CRO, person, program and date is invented. CRO names are
fictional and stated as such in the README. No real study, molecule,
indication or organization appears anywhere in the repository.

## Consequences

Changing the generator means regenerating the fixtures and the gold answers
in the same commit, and saying so in the commit body. That friction is
deliberate: it makes "the benchmark moved" a visible event. The dataset is
also small enough to read, which makes a disagreement about a gold answer
settleable by opening the file.

## Enforced by

- M1: `tests/test_generator.py::test_regenerating_reproduces_the_committed_fixtures`,
  `::test_two_runs_of_the_generator_agree`,
  `::test_writing_fixtures_elsewhere_produces_the_same_bytes`, and
  `::test_no_real_organization_appears`. `bpa generate --check` runs the same
  comparison by hand.
- M0: the README's non-goals state that all data is synthetic and all CRO
  names fictional; `tests/test_project.py::test_the_readme_states_every_non_goal`.

## Known gaps

Synthetic data generated to be learnable is easier than real data. The
forecaster's backtest result (M4) is a result on this dataset, and
`docs/forecasting.md` says so.
