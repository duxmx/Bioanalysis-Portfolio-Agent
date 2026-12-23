# M1: Connectors and synthetic data - Design

- **Status:** Agreed
- **Implements:** M1-REQ-01 to M1-REQ-05

## Approach

```
src/portfolio_agent/
  connectors/
    models.py      pydantic models crossing the connector boundary
    base.py        PortfolioSource and SampleTracker Protocols
    mock.py        both mocks, reading committed fixtures
  generate.py      the deterministic generator, and the planted-mess registry
fixtures/
  workfront.json   projects and tasks, Workfront-shaped
  samples.json     the sample tracker's own shape
tests/
  test_connector_contract.py   runs against any implementation
  test_generator.py            determinism, and every planted case present
```

## Decisions

**Adapted from Countersign, not rewritten.** `errors.py` and the frozen
pydantic base in `models.py` are near-copies; `base.py`, `mock.py` and the
contract-test harness follow its structure with this project's objects. Each
module names its source file in its docstring.

One thing is deliberately dropped: Countersign's `OutcomeUnknown`, raised when
a call that changes something fails without saying whether the change landed.
Nothing here changes anything, so there is no uncertain outcome to represent
(ADR-0001). Its absence is the read-only rule showing up in the error model.

**The generator writes fixtures; the mocks only read them.** The alternative,
generating at test time, would make the fixtures invisible and let a change to
the generator silently rewrite every gold answer in M7. Committed fixtures can
be read in a pull request, and `test_generator.py` fails when regeneration
produces anything different.

**The planted mess is a data structure, not a comment.** `PLANTED_CASES` in
`generate.py` names each case (the CRO spellings, the complete-with-no-date
project, the duplicate, the injection note) with the record it affects. The
generator plants from it and the tests assert against it, so a case cannot be
documented and absent, or planted and undocumented. M2's tests consume the
same registry.

**Rejected records, not exceptions.** A record the mock cannot parse comes
back in a `rejected` tuple with a reason, following Countersign's `MailBatch`.
Raising would let one malformed record hide the other thirty-nine, and
dropping it silently is what ADR-0005 exists to prevent.

**Status codes are enums, not strings.** `ProjectStatus` and `TaskStatus` hold
the verified codes. A code outside them is a rejected record rather than a
silent pass-through, which is how M2 learns about a tenant's custom status.

**Two separate date representations.** The portfolio emits ISO-8601 datetimes
as Workfront does; the tracker emits plain dates. Normalizing them is M2's
job, so M1 must not do it early and hide the problem.

## Alternatives considered

| Option | Why not |
|---|---|
| One connector protocol with a mode flag | The systems are different on purpose. One protocol would invite shared code and hide exactly the join problem CAP-07 is about. |
| Generate fixtures at test time from the seed | Invisible in review, and a generator change would quietly move M7's gold answers rather than failing. |
| Raise on an unparseable record | One bad record would hide the rest, and the data-quality report in M2 needs them counted, not thrown. |
| Fuzzy-match the CRO spellings in the mock | ADR-0005. The mess must survive the connector intact; resolving it is M2's job and must be visible. |

## Risks and open questions

- **The custom-field shape is inferred, not verified**
  (`docs/workfront-shape.md`). If a real response differs, only `mock.py` and
  the fixtures change; the canonical schema does not depend on it. Recorded in
  the README rather than hidden.
- **Making the slip signal learnable risks making it trivial.** If a CRO's
  slip ratio is too clean, M4's model beats the baseline for uninteresting
  reasons. The generator adds per-milestone noise around each CRO's ratio, and
  M4 reports the honest result either way.

## Verification

| Requirement | How it is shown |
|---|---|
| M1-REQ-01a to 01c | `test_connector_contract.py`, parametrized over both mocks |
| M1-REQ-01d | `test_connector_contract.py::test_an_unparseable_record_is_rejected_with_a_reason` |
| M1-REQ-02a, 02b | `test_connector_contract.py::test_every_project_matches_the_verified_workfront_fields` |
| M1-REQ-02c | `test_connector_contract.py::test_custom_fields_use_de_prefixed_keys` |
| M1-REQ-02d | `test_generator.py::test_the_mock_uses_the_field_names_the_document_records` |
| M1-REQ-03a, 03b | `test_generator.py::test_the_dataset_has_the_planned_shape` |
| M1-REQ-03c | `test_generator.py::test_regenerating_reproduces_the_committed_fixtures` |
| M1-REQ-03d | `test_generator.py::test_no_real_organization_appears` |
| M1-REQ-04a to 04f | `test_generator.py::test_every_planted_case_is_present`, parametrized over `PLANTED_CASES` |
| M1-REQ-05a to 05c | `test_connector_contract.py` sample-tracker cases |
