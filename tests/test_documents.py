"""The documents, checked against the repository and the code (M9-REQ-04).

A link that leads nowhere, a command that was renamed or a term nobody explained is easy
to miss in a review, and is the first thing a new reader meets.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from portfolio_agent.cli import SUBCOMMANDS
from portfolio_agent.query import QUERIES
from portfolio_agent.standardize import Problem, reference
from portfolio_agent.web import views

REPOSITORY = Path(__file__).resolve().parent.parent
DOCS = REPOSITORY / "docs"

LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.M)
CODE_BLOCK = re.compile(r"^```.*?^```", re.M | re.S)


def _documents() -> list[Path]:
    """Every Markdown file git knows, or every one outside hidden folders if there is no git."""
    try:
        listed = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
            cwd=REPOSITORY, capture_output=True, text=True, check=True,
        ).stdout.split("\n")  # fmt: skip
        found = [REPOSITORY / name for name in listed if name]
    except (OSError, subprocess.CalledProcessError):
        found = [
            path
            for path in REPOSITORY.rglob("*.md")
            if not any(part.startswith(".") for part in path.relative_to(REPOSITORY).parts)
        ]
    return sorted(path for path in found if path.is_file())


def _anchors(path: Path) -> set[str]:
    """The fragments GitHub gives a document's headings."""
    text = CODE_BLOCK.sub("", path.read_text(encoding="utf-8"))
    plain = (re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h) for h in HEADING.findall(text))
    return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in plain}


def test_the_documents_are_found():
    """Covers: M9-REQ-04a. Without this the next test could pass on nothing."""
    names = {path.name for path in _documents()}
    assert {"README.md", "glossary.md", "limitations.md"} <= names


@pytest.mark.parametrize(
    "path", _documents(), ids=lambda path: path.relative_to(REPOSITORY).as_posix()
)
def test_every_link_between_documents_leads_somewhere(path: Path):
    """Covers: M9-REQ-04a"""
    text = CODE_BLOCK.sub("", path.read_text(encoding="utf-8"))
    for target in LINK.findall(text):
        if re.match(r"[a-z]+:", target) or "<" in target:
            continue
        name, _, fragment = target.partition("#")
        linked = (path.parent / name).resolve() if name else path
        assert linked.exists(), target
        if fragment and linked.suffix == ".md":
            assert fragment in _anchors(linked), target


def test_every_command_in_a_document_exists():
    """Covers: M9-REQ-04a"""
    known = {subcommand.name for subcommand in SUBCOMMANDS}
    for path in [REPOSITORY / "README.md", *sorted(DOCS.glob("*.md"))]:
        text = path.read_text(encoding="utf-8")
        for command, argument in re.findall(r"(?:`|^)bpa ([a-z]+)(?: ([a-z_]+)\b)?", text, re.M):
            assert command in known, (path.name, command)
            if command == "query" and argument:
                assert argument in QUERIES, (path.name, argument)


def test_the_glossary_explains_every_term_the_code_knows():
    """Covers: M9-REQ-02a"""
    glossary = (DOCS / "glossary.md").read_text(encoding="utf-8")
    explained = {
        term
        for line in glossary.splitlines()
        if line.startswith("| **")
        for term in re.findall(r"\*\*([^*]+)\*\*", line.split(" | ")[0])
    }
    known = [*reference.PHASES, *reference.ASSAY_TYPES, *reference.MILESTONE_KINDS]
    statuses = {*reference.STUDY_STATUS.values(), *reference.MILESTONE_STATUS.values()}
    known += [views.STATUS[status] for status in statuses]
    assert set(known) <= explained, set(known) - explained


def test_every_data_problem_is_explained():
    """Covers: M9-REQ-02a"""
    standards = (DOCS / "data-standards.md").read_text(encoding="utf-8")
    assert [p.value for p in Problem if f"| `{p.value}` |" not in standards] == []
