# Specs

Every milestone is planned before it is built. The rhythm is the
scientific-method cycle translated to software: state the hypothesis, run the
experiment, keep the log, then write the analysis.

| Step | Artifact | Commit |
|---|---|---|
| 1. Plan (the hypothesis) | `requirements.md`, `design.md`, `tasks.md` | `docs(specs): plan M<n> ...`, pushed **before any code** |
| 2. Build (the experiment) | code and tests, one task at a time | one or more commits per task, pushed after each |
| 3. Log | test output and the CI run for every push | automatic |
| 4. Analyse | `results.md`: what matched the plan, what did not, what changed and why | `docs(specs): record M<n> results`, then the pull request |

Pushing the plan first means the history shows what was intended before it
shows what was built, so drift between the two is visible rather than quietly
rewritten.

## Layout

```
specs/
  _templates/              copy to start a milestone
  m<n>-<slug>/
    requirements.md        WHAT and WHY, with acceptance criteria
    design.md              HOW, and the alternatives rejected
    tasks.md               ordered, commit-sized steps
    results.md             written last: the analysis
```

## IDs

| Kind | Format | Example | Lives in |
|---|---|---|---|
| Capability | `CAP-<nn>` | `CAP-09` | `docs/traceability.md` |
| Requirement | `M<n>-REQ-<nn>` | `M2-REQ-03` | `requirements.md` |
| Acceptance criterion | `M<n>-REQ-<nn><letter>` | `M2-REQ-03a` | `requirements.md` |
| Task | `M<n>-T<nn>` | `M2-T04` | `tasks.md` |
| Decision | `ADR-<nnnn>` | `ADR-0004` | `docs/adr/` |
| Bug | `BUG-<nnn>` | `BUG-001` | GitHub issue title |

IDs are permanent: never renumbered, never reused.

## Citing IDs

Commits put IDs in a `Refs:` footer, not the subject:

```
feat(store): record every value standardization could not map

Refs: M2-REQ-05, M2-T07
```

Tests are named for the behaviour they show, and their docstring carries a
`Covers:` line:

```python
def test_three_spellings_of_one_cro_resolve_to_one_id(store):
    """Alias mapping collapses the documented name variants.

    Covers: M2-REQ-02a, ADR-0005
    """
```

## Changing a spec

- **Before the milestone merges:** edit freely. Plans change while building,
  and `results.md` records how and why.
- **After it merges, the spec is frozen.** A later change gets a new spec
  folder that links back, and a changed decision gets a superseding ADR.
- A dropped requirement is marked `Withdrawn: <reason>`, never deleted.
