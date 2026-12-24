"""The portfolio pages, for the server and the demo alike (M8-REQ-01).

Each function asks the query layer and returns the name of a template and what goes in
it. ``Link`` turns a page into an address, which is the only thing the two differ in.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any

import jinja2

from portfolio_agent import query as q
from portfolio_agent.query.forecasts import MOST
from portfolio_agent.web import views
from portfolio_agent.web.security import PAGE_POLICY

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
REPOSITORY = "https://github.com/duxmx/Bioanalysis-Portfolio-Agent"

Page = tuple[str, dict[str, Any]]
Link = Callable[..., str]

# What "soon" means on the overview: due within this many days of the data's date, and
# more likely late than not.
SOON_DAYS = 60
LIKELY = 0.5


def environment() -> jinja2.Environment:
    """Escaping is on for every template, and a name that is not defined is an error.

    Adapted from ``_environment`` in Countersign's ``src/countersign/web/app.py``.
    """
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(HERE / "templates"),
        autoescape=True,
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    for name in (
        "known", "status", "problem", "tool", "call_status", "ended",
        "day", "days", "percent", "chance", "answer",
    ):  # fmt: skip
        env.filters[name] = getattr(views, name)
    env.globals["page_policy"] = PAGE_POLICY
    env.globals["repository"] = REPOSITORY
    return env


def overview(conn: sqlite3.Connection) -> Page:
    forecasts = q.forecast_slip(conn, include_overdue=False, limit=MOST)
    until = forecasts.as_of + timedelta(days=SOON_DAYS)
    everything = q.forecast_slip(conn, limit=MOST)
    return "overview.html", {
        "summary": q.portfolio_summary(conn, "cro"),
        "overdue": q.overdue_milestones(conn),
        "stalled": {f.milestone_id for f in everything.forecasts if f.stalled},
        "stalled_count": everything.stalled_count,
        "samples": q.sample_status(conn),
        "problems": q.data_quality_report(conn),
        "soon": [
            f
            for f in forecasts.forecasts
            if f.planned_end <= until and f.late_chance is not None and f.late_chance > LIKELY
        ],
        "soon_days": SOON_DAYS,
    }


def studies(conn: sqlite3.Connection) -> Page:
    return "studies.html", {"found": q.list_studies(conn)}


def cro(conn: sqlite3.Connection, cro_id: str) -> Page:
    return "cro.html", {
        "card": q.cro_scorecard(conn, cro_id),
        "found": q.list_studies(conn, cro=cro_id),
        "forecast": q.forecast_slip(conn, cro=cro_id, limit=MOST),
    }


def study(conn: sqlite3.Connection, study_id: str) -> Page:
    samples = q.sample_status(conn, study_id=study_id)
    return "study.html", {
        "detail": q.get_study(conn, study_id),
        "samples": samples.records[0] if samples.records else None,
        "forecast": q.forecast_slip(conn, study_id=study_id, limit=MOST),
    }


def problems(conn: sqlite3.Connection) -> Page:
    return "problems.html", {"report": q.data_quality_report(conn)}
