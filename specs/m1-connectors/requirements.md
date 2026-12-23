# M1: Connectors and synthetic data - Requirements

- **Status:** Shipped (frozen)
- **Traces to:** CAP-07, CAP-14, CAP-03
- **Related ADRs:** ADR-0003, ADR-0007, ADR-0008

## Problem

Nothing produces data yet. M2 cannot standardize, M3 cannot query and M7
cannot score gold answers until two source systems exist, disagree with each
other in documented ways, and produce the same bytes on every run.

The two systems are deliberately different in shape: one Workfront-shaped
(`ID`, camelCase, three-letter status codes), one not (its own IDs, snake_case,
its own status words). Joining them on a standardized study ID is the point.

## Requirements

### M1-REQ-01: Two source protocols with mocks

WHEN code needs portfolio or sample data THE SYSTEM SHALL reach it through a
`Protocol`, so a live implementation could replace the mock without changing
a caller.

- **M1-REQ-01a** `PortfolioSource` returns projects and tasks; `SampleTracker`
  returns sample counts per study.
- **M1-REQ-01b** One contract test suite runs against any implementation of
  each protocol, so a live connector added later inherits the same checks.
- **M1-REQ-01c** Both mocks read committed fixtures and touch no network.
- **M1-REQ-01d** A record the connector cannot parse is returned as a rejected
  record with a reason, never dropped and never guessed at.

### M1-REQ-02: Workfront-shaped portfolio records

WHEN the portfolio mock returns a project or task THE SYSTEM SHALL use the
field names, types and status codes verified in `docs/workfront-shape.md`.

- **M1-REQ-02a** Project fields are `ID`, `name`, `status`,
  `plannedStartDate`, `plannedCompletionDate`, `actualCompletionDate`,
  `percentComplete`, `portfolioID`, `programID`.
- **M1-REQ-02b** Project status is one of `PLN`, `CUR`, `ONH`, `CPL`, `DED`;
  task status is one of `NEW`, `INP`, `CPL`.
- **M1-REQ-02c** Custom fields appear under `parameterValues` with
  `DE:`-prefixed keys, carrying study ID, phase, CRO, assay type and
  therapeutic area. `docs/workfront-shape.md` records this as inferred, not
  verified.
- **M1-REQ-02d** A test reads the field names and status codes from the
  documented tables, so the mock and the document cannot drift apart.

### M1-REQ-03: A deterministic generator

WHEN the generator runs with the project's seed THE SYSTEM SHALL produce
byte-identical fixtures (ADR-0008).

- **M1-REQ-03a** About 40 studies across 6 programs, 8 fictional CROs and 3
  assay types, each with 4 to 6 milestones.
- **M1-REQ-03b** Completed history with realistic slips, where some CROs are
  reliably slower on certain milestone kinds, so M4 has a signal to find.
- **M1-REQ-03c** Regenerating from the seed reproduces the committed fixtures
  exactly; the test fails if the generator moves.
- **M1-REQ-03d** No real study, molecule, indication or organization appears.
  CRO names are fictional.

### M1-REQ-04: Documented mess, each case testable

WHEN the generator produces fixtures THE SYSTEM SHALL plant each kind of mess
that M2 must handle, and name it in one place tests can read.

- **M1-REQ-04a** CRO name variants: at least one CRO appears under three
  spellings differing in case, abbreviation and suffix.
- **M1-REQ-04b** At least one project is `CPL` with no `actualCompletionDate`.
- **M1-REQ-04c** At least one record has a date in the wrong field, and one
  has a required date missing.
- **M1-REQ-04d** At least one study is duplicated.
- **M1-REQ-04e** At least one task note contains a prompt-injection attempt
  (ADR-0003).
- **M1-REQ-04f** The planted cases are declared as data, and a test asserts
  every declared case is present in the fixtures, so a case cannot be
  documented but absent.

### M1-REQ-05: A second system that does not line up

WHEN the sample tracker returns counts THE SYSTEM SHALL use its own shape and
disagree with the portfolio in documented ways.

- **M1-REQ-05a** Fields are snake_case with its own identifiers, carrying
  samples expected, received and analyzed, and the last shipment date.
- **M1-REQ-05b** At least one study is missing from the tracker, and at least
  one tracker record names a study ID the portfolio does not have.
- **M1-REQ-05c** Its status vocabulary differs from Workfront's codes.

## Out of scope

- Standardization, the alias table and `quality_issues`. M2 consumes what this
  milestone produces.
- Any database, migration or SQL. M2.
- A live connector for either system.

## Invariants touched

- **ADR-0008** is established here: the seed, the committed fixtures and the
  regeneration test (M1-REQ-03c).
- **ADR-0003** gets its fixture: the planted injection attempt (M1-REQ-04e) is
  what M6 and M7 test against.
- **ADR-0007** holds: both mocks read files, and no test touches the network.
