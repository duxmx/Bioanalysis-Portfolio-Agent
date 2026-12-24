"""Checks made after the result on public trial records was known (M10-REQ-04).

They explain the result and do not replace it, so they are kept apart from the code that
made it (``trials.py``), which they do not change.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from statistics import mean

from portfolio_agent.forecast.backtest import FULL, Forecast, ranking
from portfolio_agent.forecast.trials import (
    CUTOFFS,
    OUTCOMES_TO,
    PLAN,
    RESAMPLES,
    SEED,
    Outcome,
    Trial,
    forecasts_at,
    milestone,
    outcome,
)


@dataclass(frozen=True)
class Cutoff:
    on: date
    forecasts: int
    # Those whose trial has finished since. Only these have an error.
    scored: int
    plan_error: float | None
    model_error: float | None


@dataclass(frozen=True)
class Finished:
    """How many trials had finished by the date a method gave them."""

    dates: int
    share: float
    # The same with unknown trials in, counted as not finished.
    dates_with_unknown: int
    share_with_unknown: float


@dataclass(frozen=True)
class Checks:
    lateness_scored: int
    model_ranking: float
    days_left_ranking: float
    # The model's ranking less the rule's, with a 95% interval from resampling sponsors.
    low: float
    high: float
    cutoffs: list[Cutoff]
    finished: dict[str, Finished]


def was_late(forecast: Forecast) -> bool | None:
    """As the main result counts it. None if it cannot be told yet."""
    planned, ended = forecast.milestone.planned_end, forecast.milestone.actual_end
    if ended:
        return ended > planned
    return True if planned < OUTCOMES_TO else None


def ranking_interval(scored: list[tuple[str, float, float, bool]]) -> tuple[float, float]:
    """For the ranking of the first chance less that of the second.

    Each entry is a sponsor, two chances of being late, and whether it was. Whole sponsors
    are resampled, as for the errors.
    """
    by_sponsor = defaultdict(list)
    for sponsor, *entry in scored:
        by_sponsor[sponsor].append(entry)
    groups = [by_sponsor[s] for s in sorted(by_sponsor)]
    draw = random.Random(SEED)
    found = []
    for _ in range(RESAMPLES):
        chosen = [entry for group in draw.choices(groups, k=len(groups)) for entry in group]
        first = ranking([(a, late) for a, _, late in chosen])
        second = ranking([(b, late) for _, b, late in chosen])
        if first is not None and second is not None:
            found.append(first - second)
    found.sort()
    edge = math.floor(len(found) * 0.025)
    return found[edge], found[-edge - 1]


def _error(forecasts: list[Forecast]) -> float | None:
    errors = [
        abs((f.milestone.actual_end - f.predicted).days)
        for f in forecasts
        if f.milestone.actual_end
    ]
    return mean(errors) if errors else None


def check(trials: list[Trial]) -> Checks:
    stood = {t.number: outcome(t) for t in trials}
    used = (Outcome.FINISHED, Outcome.RUNNING, Outcome.UNKNOWN)
    milestones = [milestone(t, stood[t.number]) for t in trials if stood[t.number] in used]
    made = [f for cutoff in CUTOFFS for f in forecasts_at(milestones, cutoff)[0]]
    by_method = {name: [f for f in made if f.method == name] for name in (PLAN, FULL)}

    def known(forecast: Forecast) -> bool:
        return stood[forecast.milestone.milestone_id] is not Outcome.UNKNOWN

    def not_yet_due(forecast: Forecast) -> bool:
        return forecast.milestone.planned_end > forecast.cutoff

    # The simple rule: the fewer days left until the planned date, the likelier to be late.
    scored = [
        (f.milestone.cro_id, f.late_chance, -(f.milestone.planned_end - f.cutoff).days, late)
        for f in by_method[FULL]
        if known(f) and not_yet_due(f) and (late := was_late(f)) is not None
    ]
    low, high = ranking_interval(scored)

    cutoffs = []
    for cutoff in CUTOFFS:
        plan, model = ([f for f in by_method[n] if f.cutoff == cutoff] for n in (PLAN, FULL))
        ended = sum(f.milestone.actual_end is not None for f in model)
        cutoffs.append(Cutoff(cutoff, len(model), ended, _error(plan), _error(model)))

    finished = {}
    for name, forecasts in by_method.items():
        # Chosen by the date forecast and not by what happened, so none is left out for
        # being unfinished.
        dated = [f for f in forecasts if not_yet_due(f) and f.predicted <= OUTCOMES_TO]
        by_then = [
            (f.milestone.actual_end is not None and f.milestone.actual_end <= f.predicted, known(f))
            for f in dated
        ]
        without = [done for done, is_known in by_then if is_known]
        finished[name] = Finished(
            len(without), mean(without), len(by_then), mean(done for done, _ in by_then)
        )

    return Checks(
        lateness_scored=len(scored),
        model_ranking=ranking([(a, late) for _, a, _, late in scored]),
        days_left_ranking=ranking([(b, late) for _, _, b, late in scored]),
        low=low,
        high=high,
        cutoffs=cutoffs,
        finished=finished,
    )
