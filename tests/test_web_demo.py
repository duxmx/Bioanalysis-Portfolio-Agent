"""The public demo, read as files (M8-REQ-04, ADR-0012)."""

from __future__ import annotations

from urllib.parse import urlsplit

import pytest
from test_web import Tags, assert_harmless

from portfolio_agent.cli import main
from portfolio_agent.evaluation import run as r
from portfolio_agent.web import demo
from portfolio_agent.web.pages import REPOSITORY


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo")
    demo.write(folder)
    return folder


def test_every_link_leads_to_a_file(folder):
    """Covers: M8-REQ-04a, M8-REQ-04c"""
    pages = list(folder.rglob("*.html"))
    assert len(pages) == 53
    for page in pages:
        html = page.read_text(encoding="utf-8")
        ids = {attrs.get("id") for _, attrs in Tags(html).found}
        for tag, attrs in Tags(html).found:
            href = attrs.get("href")
            if tag not in ("a", "link") or (href or "").startswith(REPOSITORY):
                continue
            parts = urlsplit(href)
            assert not parts.scheme and not href.startswith("/"), href
            if parts.path:
                assert (page.parent / parts.path).is_file(), (page.name, href)
            elif parts.fragment != "main":
                assert parts.fragment in ids


def test_the_demo_has_no_form_and_says_it_is_recorded(folder):
    """Covers: M8-REQ-04b, M8-REQ-04c"""
    for page in folder.rglob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert_harmless(html)
        assert not Tags(html).named("form")
        assert "answers are recorded, not live" in html
        assert 'http-equiv="Content-Security-Policy"' in html


def test_every_recorded_answer_is_there_with_its_score(folder):
    """Covers: M8-REQ-04b"""
    html = (folder / "answers.html").read_text(encoding="utf-8")
    assert html.count('class="answer"') == 90
    assert "41 of 45" in html
    assert "44 of 45" in html
    assert html.count("<h4>") >= 90
    wrong = html.count('<span class="problem">wrong</span> <span class="quiet">(')
    assert wrong == 5


def test_the_panel_offers_every_question_and_marks_the_wrong_answers(folder):
    """Covers: M8-REQ-04e"""
    html = (folder / "assistant.html").read_text(encoding="utf-8")
    picks = [a["data-pick"] for a in Tags(html).named("details") if "data-pick" in a]
    assert len(set(picks)) == len(picks) == 45
    assert html.count("This answer was scored wrong") == 4
    assert "does not take new questions" in html
    study = Tags((folder / "study" / "ST-001.html").read_text(encoding="utf-8"))
    assert study.named("dialog")[0]["data-address"] == "../assistant.html"


def test_nothing_private_is_in_the_demo(folder, monkeypatch, tmp_path):
    """Covers: M8-REQ-04c"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-key-that-must-not-appear")
    demo.write(tmp_path / "again")
    for path in (tmp_path / "again").rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert "a-key-that-must-not-appear" not in text
            assert str(tmp_path) not in text
            assert text == (folder / path.relative_to(tmp_path / "again")).read_text(
                encoding="utf-8"
            )


def test_a_folder_with_something_else_in_it_is_left_alone(tmp_path, capsys):
    """Covers: M8-REQ-04a"""
    (tmp_path / "mine.txt").write_text("mine", encoding="utf-8")
    assert main(["demo", str(tmp_path)]) == 1
    assert "nothing was written" in capsys.readouterr().err
    assert [p.name for p in tmp_path.iterdir()] == ["mine.txt"]
    assert main(["demo", str(tmp_path / "new")]) == 0
    assert main(["demo", str(tmp_path / "new")]) == 0


def test_the_answers_come_from_the_test_runs():
    """Covers: M8-REQ-04b"""
    _, context = demo.recorded()
    assert [model for model, _ in context["scores"]] == list(r.TEST_MODELS)


def test_without_the_recorded_answers_nothing_is_written(tmp_path, monkeypatch, capsys):
    """Covers: M8-REQ-04a. An installed package does not have them."""
    monkeypatch.setattr(r, "RUNS", tmp_path / "none")
    assert main(["demo", str(tmp_path / "new")]) == 1
    assert "clone" in capsys.readouterr().err
    assert not (tmp_path / "new").exists()
