## What and why

<!-- One paragraph: the reasoning, not the diff. -->

## Traceability

- **Requirements covered:** <!-- e.g. M2-REQ-02, M2-REQ-03a -->
- **Tasks completed:** <!-- e.g. M2-T03, ticked in specs/m2-*/tasks.md -->
- **Capabilities served:** <!-- e.g. CAP-01 -->
- **ADRs added, superseded or now enforced:** <!-- e.g. ADR-0005 enforced -->
- **Results:** <!-- specs/m<n>-*/results.md -->

## Invariants (ADR-0001 to ADR-0008)

- [ ] No invariant affected
- [ ] An invariant is affected, and the superseding ADR is linked above

## Verification

<!-- Which tests prove each requirement; any manual check, precisely enough
to repeat. -->

- [ ] `pytest`, `ruff check .` and `ruff format --check .` pass
- [ ] Runs with zero credentials, no network and no live system
- [ ] Nothing claimed in the README or the docs that the code does not do
- [ ] `docs/traceability.md` and the relevant ADRs' `Enforced by` updated

## Known gaps

<!-- Anything worked around, stubbed or unverified. "None" only if you looked. -->
