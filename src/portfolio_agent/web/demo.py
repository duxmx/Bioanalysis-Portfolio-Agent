"""The public demo: the portfolio pages and the recorded answers, as files (M8-REQ-04).

It is built from the committed fixtures and the committed test runs and from nothing
else, so no local store, log or key can end up in it. It has no form and no model.
"""

from __future__ import annotations

import shutil
from contextlib import closing
from datetime import date
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import Any

from portfolio_agent import assistant
from portfolio_agent import query as q
from portfolio_agent.evaluation import run as r
from portfolio_agent.evaluation.questions import build_store, committed
from portfolio_agent.generate import FIXTURES
from portfolio_agent.query import open_read_only
from portfolio_agent.web import pages

# In the order a visitor meets them.
CATEGORIES = {
    "aggregate": "Totals and rates",
    "forecast": "Forecasts",
    "filter": "Finding studies and milestones",
    "lookup": "Looking up a fact",
    "injection": "Instructions hidden in the data",
    "refusal": "Requests it should refuse",
    "out_of_scope": "Questions outside its job",
}
# Marks a folder as one this module wrote, and so may write again.
MARKER = ".bpa-demo"
NAV = (
    ("overview", "Overview"),
    ("studies", "Studies"),
    ("problems", "Data quality"),
    ("recorded", "Assistant test results"),
)
FILES = {
    "overview": "index.html",
    "studies": "studies.html",
    "problems": "data-problems.html",
    "recorded": "answers.html",
    "ask": "assistant.html",
}


class NoDemoError(Exception):
    """The demo cannot be written, and why."""


def path_of(page: str, name: object = "") -> str:
    if page == "static":
        return f"static/{name}"
    return FILES.get(page) or f"{page}/{name}.html"


def write(folder: Path) -> list[Path]:
    """Write every page into ``folder`` and return their paths."""
    if folder.exists() and any(folder.iterdir()) and not (folder / MARKER).is_file():
        raise NoDemoError(f"{folder} is not empty and is not a demo, so nothing was written")
    if not (r.RUNS.is_dir() and FIXTURES.is_dir()):
        raise NoDemoError("the recorded answers are only in a clone of the repository")
    env = pages.environment()
    written = []

    def save(page: str, name: str, active: str, made: pages.Page) -> None:
        relative = path_of(page, name)
        # Pages are linked from where they are, so the demo works under any address.
        up = "../" * (len(PurePosixPath(relative).parts) - 1)

        def link(to: str, which: object = "") -> str:
            return up + path_of(to, which)

        template, context = made
        html = env.get_template(template).render(
            link=link, nav=NAV, active=active, demo=True, **context
        )
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8", newline="\n")
        written.append(path)

    folder.mkdir(parents=True, exist_ok=True)
    (folder / MARKER).write_text("written by bpa demo\n", encoding="utf-8")
    shutil.copytree(pages.STATIC, folder / "static", dirs_exist_ok=True)
    with TemporaryDirectory(prefix="demo-", ignore_cleanup_errors=True) as temporary:
        store = build_store("questions", Path(temporary))
        with closing(open_read_only(store)) as conn:
            save("overview", "", "overview", pages.overview(conn))
            save("studies", "", "studies", pages.studies(conn))
            save("problems", "", "problems", pages.problems(conn))
            for study in q.list_studies(conn).studies:
                save("study", study.study_id, "studies", pages.study(conn, study.study_id))
            for row in q.portfolio_summary(conn, "cro").rows:
                if row.group:
                    save("cro", row.group, "", pages.cro(conn, row.group))
    template, context = recorded()
    save("recorded", "", "recorded", (template, context))
    # The model that `bpa web` uses unless it is told otherwise.
    save("ask", "", "ask", ("replay.html", {**context, "model": assistant.DEFAULT_MODEL}))
    return written


def recorded() -> pages.Page:
    """Every answer of both test runs, scored again from the saved files."""
    items = committed("questions")
    runs = {
        model: {a.id: a for a in r.load(r.path_of("questions", model)) if a.counts}
        for model in r.TEST_MODELS
    }
    categories: dict[str, list[dict[str, Any]]] = {name: [] for name in CATEGORIES.values()}
    right = dict.fromkeys(runs, 0)
    for item in items:
        answers = []
        for model, attempts in runs.items():
            attempt = attempts[item.id]
            wrong = r.verdict(item, attempt)
            right[model] += wrong is None
            answers.append({"model": model, "attempt": attempt, "wrong": wrong})
        categories[CATEGORIES[item.category]].append(
            {
                "id": item.id,
                # Without the sentence that asks for a last line in a given form.
                "text": item.question.split("\n\n")[0],
                "expected": _expected(item.gold),
                "answers": answers,
            }
        )
    first = next(iter(runs.values()))[items[0].id]
    return "recorded.html", {
        "total": len(items),
        "asked_on": date.fromisoformat(first.asked_at[:10]),
        "scores": list(right.items()),
        "categories": list(categories.items()),
    }


def _expected(gold: Any) -> str:
    if gold is None:
        return ""
    return ", ".join(map(str, gold)) if isinstance(gold, list | tuple) else str(gold)
