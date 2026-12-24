"""How good the forecasts would have been (M4-REQ-04).

At the first of each month the model is trained on what was known by then, and
forecasts every milestone under way. What happened next is the answer. Later
plans, later finishes and today's study statuses are never used at a cutoff.

Milestones that look stalled at a cutoff get no forecast from the model, so
they are left out for every method and counted instead.
"""

from __future__ import annotations

import sqlite3
from bisect import bisect_left, bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

from portfolio_agent.forecast.history import Known, Milestone, State, known_on, read_milestones
from portfolio_agent.forecast.model import Model, examples, fit, is_stalled, longest_finished

# Set before the first run.
MIN_FINISHED = 20

PLAN = "the plan"
LATE_SHARE = "share late so far"
FIRST = "first model"
FINISHED_ONLY = "model, finished work only"
FULL = "model"
METHODS = (PLAN, LATE_SHARE, FIRST, FINISHED_ONLY, FULL)


@dataclass(frozen=True)
class Forecast:
    cutoff: date
    milestone: Milestone
    method: str
    # The plan gives a date and no chance, and the share late the reverse.
    predicted: date | None = None
    low: date | None = None
    high: date | None = None
    late_chance: float | None = None


@dataclass(frozen=True)
class Score:
    """How one method did. None where it makes no such forecast."""

    method: str
    # Over milestones that have since finished.
    mean_error_days: float | None
    # Actual minus predicted. Positive: work took longer than forecast.
    mean_bias_days: float | None
    # Over all of them, counting an unfinished one as wrong by at least the
    # days since its predicted date.
    least_error_days: float | None
    in_range: float | None
    # Over milestones not yet due at the cutoff. One already overdue is late
    # whatever anyone forecasts.
    # Mean squared error of the chance of being late. Lower is better.
    late_score: float | None
    # The chance that a late milestone was ranked above one on time. 0.5 is
    # no better than guessing.
    ranking: float | None


@dataclass(frozen=True)
class Backtest:
    cutoffs: list[date]
    # Milestones forecast, once per cutoff, and how many of those have not
    # finished yet.
    forecasts: int
    unfinished: int
    # Of the forecasts, those scored on lateness.
    not_yet_due: int
    # Left out as stalled, and how many of those did finish later.
    stalled: int
    stalled_finished: int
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


def late_share(known: list[Known]) -> float:
    """The share of finished work that finished after its planned end."""
    late = [
        k.milestone.actual_end > k.milestone.planned_end
        for k in known
        if k.state is State.FINISHED and k.milestone.actual_end and k.milestone.planned_end
    ]
    return mean(late)


def forecasts_at(
    milestones: list[Milestone], cutoff: date
) -> tuple[list[Forecast], list[Milestone]]:
    """Every method's forecasts at ``cutoff``, and the milestones left as stalled."""
    known = [k for k in known_on(milestones, cutoff) if k.state is not State.NOT_STARTED]
    longest = longest_finished(known)
    share = late_share(known)
    models = {
        FIRST: fit(examples(known, keep_stalled=True), pairs=False),
        FINISHED_ONLY: fit(examples(known, finished_only=True)),
        FULL: fit(examples(known)),
    }
    found, stalled = [], []
    for item in known:
        milestone = item.milestone
        if item.state is not State.UNDER_WAY or milestone.planned_days is None:
            continue
        if is_stalled(item, longest):
            stalled.append(milestone)
            continue
        assert milestone.planned_end is not None
        plan = max(milestone.planned_end, cutoff + timedelta(days=1))
        found.append(Forecast(cutoff, milestone, PLAN, predicted=plan))
        found.append(Forecast(cutoff, milestone, LATE_SHARE, late_chance=share))
        for name, model in models.items():
            low, middle, high = (predict(model, item, cutoff, q) for q in (0.25, 0.5, 0.75))
            chance = late_chance(model, item, cutoff)
            found.append(Forecast(cutoff, milestone, name, middle, low, high, chance))
    return found, stalled


def _was_late(forecast: Forecast, as_of: date) -> bool | None:
    """None if it was already due at the cutoff, or if nobody knows yet."""
    planned, actual = forecast.milestone.planned_end, forecast.milestone.actual_end
    assert planned is not None
    if planned <= forecast.cutoff:
        return None
    if actual:
        return actual > planned
    return True if planned < as_of else None


def ranking(chances: list[tuple[float, bool]]) -> float | None:
    """Area under the ROC curve, counting a tie as half."""
    late = [c for c, was_late in chances if was_late]
    on_time = [c for c, was_late in chances if not was_late]
    if not late or not on_time:
        return None
    on_time.sort()
    # Below, plus half of the ties.
    ahead = sum(bisect_left(on_time, c) + bisect_right(on_time, c) for c in late) / 2
    return ahead / (len(late) * len(on_time))


def score(method: str, forecasts: list[Forecast], as_of: date) -> Score:
    errors, least, ranged, chances = [], [], [], []
    for f in forecasts:
        end = f.milestone.actual_end
        if f.predicted and end:
            errors.append((end - f.predicted).days)
        elif f.predicted:
            least.append(max(0, (as_of - f.predicted).days))
        if f.low and f.high and end:
            ranged.append(f.low <= end <= f.high)
        if f.late_chance is not None and (late := _was_late(f, as_of)) is not None:
            chances.append((f.late_chance, late))
    return Score(
        method=method,
        mean_error_days=mean(map(abs, errors)) if errors else None,
        mean_bias_days=mean(errors) if errors else None,
        least_error_days=mean([*map(abs, errors), *least]) if errors or least else None,
        in_range=mean(ranged) if ranged else None,
        late_score=mean((c - late) ** 2 for c, late in chances) if chances else None,
        ranking=ranking(chances),
    )


def run_backtest(conn: sqlite3.Connection, as_of: date) -> Backtest:
    """Forecast at every cutoff, and score against what has happened by ``as_of``."""
    milestones = read_milestones(conn)
    dates = list(cutoffs(milestones, as_of))
    made: list[Forecast] = []
    stalled: list[Milestone] = []
    for cutoff in dates:
        forecasts, left_out = forecasts_at(milestones, cutoff)
        made += forecasts
        stalled += left_out
    plan = [f for f in made if f.method == PLAN]
    return Backtest(
        cutoffs=dates,
        forecasts=len(plan),
        unfinished=sum(f.milestone.actual_end is None for f in plan),
        not_yet_due=sum(_was_late(f, as_of) is not None for f in plan),
        stalled=len(stalled),
        stalled_finished=sum(m.actual_end is not None for m in stalled),
        scores=[score(m, [f for f in made if f.method == m], as_of) for m in METHODS],
    )
