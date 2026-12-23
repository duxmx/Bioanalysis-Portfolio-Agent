"""How good the forecasts would have been (M4-REQ-04).

At the first of each month the model is trained on what was known by then, and
forecasts every milestone under way. What happened next is the answer. Later
plans, later finishes and today's study statuses are never used at a cutoff.
"""

from __future__ import annotations

import sqlite3
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

from portfolio_agent.forecast.history import Known, Milestone, State, known_on, read_milestones
from portfolio_agent.forecast.model import Model, examples, fit

# Set before the first run, like PRIOR_EXAMPLES.
MIN_FINISHED = 20

PLAN = "the plan"
FINISHED_ONLY = "model, finished work only"
FULL = "model"


@dataclass(frozen=True)
class Forecast:
    cutoff: date
    milestone: Milestone
    method: str
    predicted: date
    # None for the plan, which claims one date and no uncertainty.
    low: date | None = None
    high: date | None = None
    late_chance: float | None = None


@dataclass(frozen=True)
class Score:
    method: str
    # Over milestones that have since finished.
    mean_error_days: float
    # Actual minus predicted. Positive: work took longer than forecast.
    mean_bias_days: float
    # Over all of them, counting an unfinished one as wrong by at least the
    # days since its predicted date.
    least_error_days: float
    in_range: float | None
    # Mean squared error of the chance of being late. Lower is better.
    late_score: float | None


@dataclass(frozen=True)
class Backtest:
    as_of: date
    cutoffs: list[date]
    forecasts: int
    milestones: int
    unfinished: int
    # The late score of always giving the share late so far.
    base_late_score: float
    scores: list[Score]


def predict(model: Model, item: Known, on: date, quantile: float) -> date:
    """The finish date of a milestone under way. Never one already past."""
    milestone = item.milestone
    assert milestone.planned_start is not None and milestone.planned_days is not None
    days = model.days(milestone.cro_id, milestone.kind, milestone.planned_days, quantile, item.days)
    return max(milestone.planned_start + timedelta(days=round(days)), on + timedelta(days=1))


def late_chance(model: Model, item: Known, on: date) -> float:
    """The chance it finishes after its planned end."""
    milestone = item.milestone
    assert milestone.planned_end is not None
    levels = 200
    # A higher quantile never gives an earlier date, so the first late level
    # can be searched for instead of trying all of them.
    first_late = bisect_left(
        range(levels),
        True,
        key=lambda i: predict(model, item, on, (i + 0.5) / levels) > milestone.planned_end,
    )
    return (levels - first_late) / levels


def cutoffs(milestones: list[Milestone], as_of: date) -> Iterator[date]:
    """The first of each month with enough history, before the data's date."""
    first = min(m.actual_end for m in milestones if m.actual_end)
    month = date(first.year, first.month, 1)
    while month < as_of:
        if sum(bool(m.actual_end and m.actual_end <= month) for m in milestones) >= MIN_FINISHED:
            yield month
        month = (month + timedelta(days=32)).replace(day=1)


def forecasts_at(milestones: list[Milestone], cutoff: date) -> list[Forecast]:
    """Every method's forecast for each milestone under way at ``cutoff``."""
    known = [k for k in known_on(milestones, cutoff) if k.state is not State.NOT_STARTED]
    models = {
        FINISHED_ONLY: fit(examples(known, finished_only=True)),
        FULL: fit(examples(known)),
    }
    found = []
    for item in known:
        milestone = item.milestone
        if item.state is not State.UNDER_WAY or milestone.planned_days is None:
            continue
        assert milestone.planned_end is not None
        plan = max(milestone.planned_end, cutoff + timedelta(days=1))
        found.append(Forecast(cutoff, milestone, PLAN, plan))
        for name, model in models.items():
            low, middle, high = (predict(model, item, cutoff, q) for q in (0.25, 0.5, 0.75))
            chance = late_chance(model, item, cutoff)
            found.append(Forecast(cutoff, milestone, name, middle, low, high, chance))
    return found


def _was_late(milestone: Milestone, as_of: date) -> bool | None:
    """None while it is unfinished and not yet due."""
    assert milestone.planned_end is not None
    if milestone.actual_end:
        return milestone.actual_end > milestone.planned_end
    return True if milestone.planned_end < as_of else None


def _score(method: str, forecasts: list[Forecast], as_of: date) -> Score:
    finished = [(f, f.milestone.actual_end) for f in forecasts if f.milestone.actual_end]
    errors = [(end - f.predicted).days for f, end in finished]
    least = [
        max(0, (as_of - f.predicted).days) for f in forecasts if f.milestone.actual_end is None
    ]
    ranged = [f.low <= end <= f.high for f, end in finished if f.low and f.high]
    chances = [
        (f.late_chance - late) ** 2
        for f in forecasts
        if f.late_chance is not None and (late := _was_late(f.milestone, as_of)) is not None
    ]
    return Score(
        method=method,
        mean_error_days=round(mean(map(abs, errors)), 1),
        mean_bias_days=round(mean(errors), 1),
        least_error_days=round(mean([*map(abs, errors), *least]), 1),
        in_range=round(mean(ranged), 2) if ranged else None,
        late_score=round(mean(chances), 3) if chances else None,
    )


def run_backtest(conn: sqlite3.Connection, as_of: date) -> Backtest:
    """Forecast at every cutoff, and score against what has happened by ``as_of``."""
    milestones = read_milestones(conn)
    dates = list(cutoffs(milestones, as_of))
    made = [f for cutoff in dates for f in forecasts_at(milestones, cutoff)]
    plan = [f for f in made if f.method == PLAN]

    base = []
    for f in plan:
        late = _was_late(f.milestone, as_of)
        if late is not None:
            history = [
                m.actual_end > m.planned_end
                for m in milestones
                if m.actual_end and m.planned_end and m.actual_end <= f.cutoff
            ]
            base.append((mean(history) - late) ** 2)

    return Backtest(
        as_of=as_of,
        cutoffs=dates,
        forecasts=len(plan),
        milestones=len({f.milestone.milestone_id for f in plan}),
        unfinished=sum(f.milestone.actual_end is None for f in plan),
        base_late_score=round(mean(base), 3),
        scores=[
            _score(method, [f for f in made if f.method == method], as_of)
            for method in (PLAN, FINISHED_ONLY, FULL)
        ],
    )
