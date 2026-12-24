"""The repository's own invariants, asserted rather than left to convention.

Three properties of this project are easy to lose in an edit nobody reviews
closely: CI could gain a secret, the Python matrix could quietly shrink, and a
document could cite an ADR that no longer exists. Each is cheap to check and
expensive to notice late, so each is a test (specs/m0-foundation/design.md).

No network, no install: these read files in the working tree.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parent.parent
WORKFLOW = REPOSITORY / ".github" / "workflows" / "ci.yml"
PYPROJECT = REPOSITORY / "pyproject.toml"
DEV_REQUIREMENTS = REPOSITORY / "requirements-dev.txt"
ADR_FOLDER = REPOSITORY / "docs" / "adr"

# The versions the project claims to support, in pyproject.toml's
# requires-python and in the README.
SUPPORTED_PYTHON = ("3.11", "3.13")

ADR_REFERENCE = re.compile(r"\bADR-(\d{4})\b")


def _configuration() -> dict:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


# --- CI: on every push, with no credentials (ADR-0007) ---------------------


def test_ci_runs_on_every_push():
    """Every branch is built, not just main.

    Covers: M0-REQ-03a, M0-REQ-03e
    """
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert 'branches: ["**"]' in workflow


def test_ci_defines_no_secrets():
    """The workflow references no secret of any kind.

    The suite must pass with no API key, no network and no live system. A
    step that needs a credential is a design change, not a workflow edit, so
    this fails on the commit that introduces one.

    Covers: M0-REQ-03b, M0-REQ-03e, ADR-0007
    """
    workflow = WORKFLOW.read_text(encoding="utf-8").lower()
    # The word appears in this file's own explanatory comment, so look for
    # the expression that would actually read one.
    assert "secrets." not in workflow
    assert "${{ secrets" not in workflow


@pytest.mark.parametrize("path", sorted(WORKFLOW.parent.glob("*.yml")), ids=lambda p: p.name)
def test_no_workflow_reads_a_secret(path: Path):
    """The demo is published by a second workflow, which must have no key either.

    Covers: M8-REQ-04c, M8-REQ-04d, ADR-0007
    """
    assert "secrets." not in path.read_text(encoding="utf-8").lower()


def test_ci_tests_the_supported_python_versions():
    """The matrix still covers the oldest and newest versions claimed.

    Covers: M0-REQ-03c, M0-REQ-03e
    """
    workflow = WORKFLOW.read_text(encoding="utf-8")
    for version in SUPPORTED_PYTHON:
        assert f'"{version}"' in workflow, f"CI no longer tests Python {version}"


def test_the_oldest_supported_version_matches_pyproject():
    """requires-python and the CI matrix agree on the floor.

    Covers: M0-REQ-03c
    """
    requires = _configuration()["project"]["requires-python"]
    assert requires == f">={SUPPORTED_PYTHON[0]}"


# --- The checks behave the same locally and in CI (M0-REQ-02) --------------


def test_ruff_is_pinned_exactly():
    """Ruff is pinned to one version, not a range.

    Ruff's output is the check itself: a new rule in a patch release would
    fail CI on code nobody touched. Every other dependency may move.

    Covers: M0-REQ-02b
    """
    lines = [
        line.strip()
        for line in DEV_REQUIREMENTS.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("ruff")
    ]
    assert len(lines) == 1, lines
    assert "==" in lines[0], f"ruff must be pinned exactly, found {lines[0]!r}"


def test_the_ruff_rule_set_is_listed_explicitly():
    """The lint rules are chosen here, not inherited from ruff's defaults.

    A ruff upgrade can change its defaults. It cannot change this list
    without a commit.

    Covers: M0-REQ-02c
    """
    selected = _configuration()["tool"]["ruff"]["lint"]["select"]
    assert selected, "no rule set selected"
    # The ones the conventions in CONTRIBUTING.md actually rely on.
    for rule in ("E", "F", "I", "UP", "B", "BLE"):
        assert rule in selected, f"rule {rule} is no longer enforced"


# --- Citations resolve (M0-REQ-04c) ----------------------------------------


def _cited_adrs() -> dict[str, set[Path]]:
    """Every ADR-nnnn cited in a tracked document, and where it was cited."""
    citations: dict[str, set[Path]] = {}
    documents = [REPOSITORY / "README.md", REPOSITORY / "CONTRIBUTING.md"]
    documents += sorted(REPOSITORY.glob("docs/**/*.md"))
    documents += sorted(REPOSITORY.glob("specs/**/*.md"))
    for document in documents:
        if not document.is_file():
            continue
        for number in ADR_REFERENCE.findall(document.read_text(encoding="utf-8")):
            citations.setdefault(number, set()).add(document.relative_to(REPOSITORY))
    return citations


def test_every_cited_adr_exists():
    """A document citing ADR-nnnn means a file exists for it.

    This project's whole traceability argument rests on its citations
    resolving. Documentation citations rot silently, so this is the test that
    earns its keep.

    Covers: M0-REQ-04c
    """
    numbers = {path.name[:4] for path in ADR_FOLDER.glob("0*.md")}
    missing = {
        cited: sorted(str(p) for p in where)
        # NNNN is the template's placeholder, not a citation.
        for cited, where in _cited_adrs().items()
        if cited not in numbers
    }
    assert not missing, f"cited but not written: {missing}"


def test_the_invariants_are_numbered_without_gaps():
    """ADR-0001 onwards, consecutive. A gap means a record was deleted.

    A superseded decision keeps its file and its number (specs/README.md), so
    a missing number is a mistake rather than a decision.

    Covers: M0-REQ-04a
    """
    numbers = sorted(int(path.name[:4]) for path in ADR_FOLDER.glob("0*.md"))
    assert numbers == list(range(1, len(numbers) + 1)), numbers


@pytest.mark.parametrize("path", sorted(ADR_FOLDER.glob("0*.md")), ids=lambda p: p.name)
def test_every_adr_records_what_enforces_it(path: Path):
    """Each decision names its status, date and what will prove it.

    An ADR with no `Enforced by` section is an opinion, not a decision.

    Covers: M0-REQ-04a
    """
    text = path.read_text(encoding="utf-8")
    assert text.startswith(f"# ADR-{path.name[:4]}:"), "heading must match the file name"
    for section in ("## Context", "## Decision", "## Consequences", "## Enforced by"):
        assert section in text, f"{path.name} has no {section}"
    assert "- **Status:**" in text
    assert "- **Date:**" in text


# --- The public documents say what the project is and is not (M0-REQ-05) ---


def test_the_readme_states_every_non_goal():
    """A reader is told what the project deliberately is not.

    The non-goals are the part a reviewer should not have to infer: synthetic
    data, a mock connector, no writes, no compliance claim, and a model that
    does not compute.

    Covers: M0-REQ-05a
    """
    readme = (REPOSITORY / "README.md").read_text(encoding="utf-8").lower()
    for claim in ("synthetic", "no live workfront", "no writes", "not glp", "does not compute"):
        assert claim in readme, f"the README no longer states: {claim}"


def test_no_tracked_document_names_an_employer():
    """The public documents describe the problem generically.

    The brief this project was built from is not tracked, and the repository
    does not name the role it targets.

    Covers: M0-REQ-05c
    """
    tracked = [REPOSITORY / "README.md", REPOSITORY / "CONTRIBUTING.md", REPOSITORY / "CLAUDE.md"]
    tracked += sorted(REPOSITORY.glob("docs/**/*.md"))
    tracked += sorted(REPOSITORY.glob("specs/**/*.md"))
    for document in tracked:
        if not document.is_file():
            continue
        text = document.read_text(encoding="utf-8").lower()
        assert "job posting" not in text, document
        assert "internship" not in text, document


def test_the_assistant_instructions_are_tracked_and_hold_no_credential():
    """CLAUDE.md is published, so it must stay free of anything secret.

    The instructions given to a coding assistant are part of this project's
    engineering method rather than a private detail, so the file is tracked.
    That makes "no credentials in it" a tested property instead of a habit.

    Covers: M0-REQ-06d
    """
    instructions = REPOSITORY / "CLAUDE.md"
    assert instructions.is_file(), "CLAUDE.md is part of the published method"

    ignore_rules = (REPOSITORY / ".gitignore").read_text(encoding="utf-8")
    assert "CLAUDE.md" not in ignore_rules, "CLAUDE.md must not be ignored"

    text = instructions.read_text(encoding="utf-8")
    secret = re.compile(
        r"sk-ant-|ANTHROPIC_API_KEY\s*=|(?i:\b(?:password|passwd|secret|token)\s*[:=]\s*\S)"
    )
    found = secret.search(text)
    assert found is None, f"CLAUDE.md appears to hold a credential: {found.group(0)!r}"


# British spellings and their US forms. The audience is a US team
# (CONTRIBUTING.md), and seven milestones of documents are still to be
# written, so the rule is a test rather than a habit.
BRITISH_SPELLINGS = {
    "programme": "program",
    "labelled": "labeled",
    "labelling": "labeling",
    "behaviour": "behavior",
    "judgement": "judgment",
    "analyse": "analyze",
    "licence": "license",
    "centre": "center",
    "modelling": "modeling",
    "organise": "organize",
    "recognise": "recognize",
    "prioritise": "prioritize",
    "summarise": "summarize",
    "normalise": "normalize",
    "authorise": "authorize",
    "defence": "defense",
    "artefact": "artifact",
    "catalogue": "catalog",
    "whilst": "while",
    "amongst": "among",
    "learnt": "learned",
    "cancelled": "canceled",
    "fulfil": "fulfill",
    "favour": "favor",
    "colour": "color",
    "honour": "honor",
    "rigour": "rigor",
    "practise": "practice",
}

# The MIT text is quoted verbatim and is not ours to re-spell.
SPELLING_EXEMPT = frozenset({"LICENSE"})


def _tracked_text_files() -> list[Path]:
    """Every tracked document and source file, found without calling git."""
    found: list[Path] = []
    for pattern in ("*.md", "docs/**/*.md", "specs/**/*.md", "src/**/*.py", "tests/**/*.py"):
        found += [p for p in REPOSITORY.glob(pattern) if p.is_file()]
    found += [REPOSITORY / "pyproject.toml", REPOSITORY / ".github" / "workflows" / "ci.yml"]
    return sorted({p for p in found if p.is_file()})


def test_the_repository_uses_us_spelling():
    """No British spelling in any tracked document, comment or identifier.

    Covers: M0-REQ-05c
    """
    pattern = re.compile(rf"\b({'|'.join(BRITISH_SPELLINGS)})\b", re.IGNORECASE)
    offenders: dict[str, list[str]] = {}
    for path in _tracked_text_files():
        if path.name in SPELLING_EXEMPT:
            continue
        # This test names the British forms in order to look for them.
        if path.name == Path(__file__).name:
            continue
        for found in pattern.findall(path.read_text(encoding="utf-8")):
            word = found.lower()
            entry = f"{path.relative_to(REPOSITORY)}: {found} -> {BRITISH_SPELLINGS[word]}"
            offenders.setdefault(word, []).append(entry)
    assert not offenders, f"British spellings found: {offenders}"
