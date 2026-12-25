"""The test of M11: both forecast gaps, on trials nobody had looked at (ADR-0015).

The rules were pushed before any outcome was fetched (``specs/m11-fresh-trials/design.md``).
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

from portfolio_agent.forecast.backtest import (
    FULL,
    Forecast,
    cutoffs,
    forecasts_at,
    ranking,
)
from portfolio_agent.forecast.finish_rate import Work, learn
from portfolio_agent.forecast.history import Milestone, read_milestones
from portfolio_agent.forecast.trials import (
    CUTOFFS,
    OUTCOMES_TO,
    RESAMPLES,
    SEED,
    Outcome,
    Trial,
    milestone,
    outcome,
)
from portfolio_agent.forecast.trials import PLAN as TRIAL_PLAN
from portfolio_agent.forecast.trials import forecasts_at as trial_forecasts_at
from portfolio_agent.forecast.trials_after import ranking_interval, was_late
from portfolio_agent.forecast.validation import portfolio
from portfolio_agent.generate import AS_OF

SEEN_FROM = date(2022, 11, 3)
# The best single delay on the first extract, of 180, 365, 540 and 730 days.
# Counted from the planned date, or from the cutoff if that has passed.
PLUS_A_YEAR = "a year past the plan"
A_YEAR = timedelta(days=365)
FINISH_RATE = "finish rate"
NEVER = "not before the end"
DAYS_LEFT = "days left"
DATES = (TRIAL_PLAN, PLUS_A_YEAR, FULL, FINISH_RATE)
CHANCES = (DAYS_LEFT, FULL, FINISH_RATE)


@dataclass(frozen=True)
class Guess:
    """What every method said about one trial at one cutoff."""

    milestone: Milestone
    cutoff: date
    unknown: bool
    dates: dict[str, date]
    chances: dict[str, float]
    late: bool | None


@dataclass(frozen=True)
class Gain:
    """One method less another, with a 95% interval from resampling whole sponsors."""

    method: str
    other: str
    value: float
    low: float
    high: float
    lower_is_better: bool

    @property
    def verdict(self) -> str:
        if self.low <= 0 <= self.high:
            return "not told apart"
        return "better" if (self.high < 0) == self.lower_is_better else "worse"


@dataclass(frozen=True)
class Scores:
    forecasts: int
    errors: dict[str, float]
    date_gains: list[Gain]
    lateness_scored: int
    share_late: float
    rankings: dict[str, float]
    squared: dict[str, float]
    ranking_gains: list[Gain]


@dataclass(frozen=True)
class Never:
    """Checked after the result: against always answering "not before the end"."""

    error: float
    gains: list[Gain]
    # Of all forecasts, the share whose trial had finished by the end.
    finished: float


@dataclass(frozen=True)
class Result:
    stood: Counter[Outcome]
    sponsors: int
    known: Scores
    # With the unknown trials counted as still open.
    everything: Scores
    finished_errors: dict[str, float]
    never: Never


def guesses_at(milestones: list[Milestone], stood: dict[str, Outcome], cutoff: date) -> list[Guess]:
    history = [
        Work(
            m.cro_id,
            m.kind,
            m.planned_end,
            m.actual_end if m.actual_end and m.actual_end <= cutoff else None,
        )
        for m in milestones
    ]
    rate = learn(history, seen_from=SEEN_FROM, on=cutoff)
    tomorrow = cutoff + timedelta(days=1)
    made: dict[str, dict[str, Forecast]] = defaultdict(dict)
    for f in trial_forecasts_at(milestones, cutoff)[0]:
        made[f.milestone.milestone_id][f.method] = f
    found = []
    for number, forecasts in made.items():
        model = forecasts[FULL]
        m = model.milestone
        work = Work(m.cro_id, m.kind, m.planned_end, None)
        found.append(
            Guess(
                milestone=m,
                cutoff=cutoff,
                unknown=stood[number] is Outcome.UNKNOWN,
                dates={
                    TRIAL_PLAN: forecasts[TRIAL_PLAN].predicted,
                    PLUS_A_YEAR: max(m.planned_end, tomorrow) + A_YEAR,
                    FULL: model.predicted,
                    FINISH_RATE: rate.middle(work, cutoff),
                },
                chances={
                    DAYS_LEFT: -(m.planned_end - cutoff).days,
                    FULL: model.late_chance,
                    FINISH_RATE: rate.late_chance(work, cutoff),
                },
                # One already due at the cutoff is certain to be late.
                late=was_late(model) if m.planned_end > cutoff else None,
            )
        )
    return found


def error(forecast: date, ended: date | None) -> int:
    """Days wrong, with both dates taken as no later than ``OUTCOMES_TO``."""
    return abs((min(forecast, OUTCOMES_TO) - min(ended or OUTCOMES_TO, OUTCOMES_TO)).days)


def mean_interval(found: Iterable[tuple[str, float]]) -> tuple[float, float]:
    """For a mean of (sponsor, value), resampling whole sponsors."""
    totals: dict[str, list[float]] = defaultdict(lambda: [0.0, 0])
    for sponsor, value in found:
        totals[sponsor][0] += value
        totals[sponsor][1] += 1
    groups = [totals[s] for s in sorted(totals)]
    draw = random.Random(SEED)
    means = []
    for _ in range(RESAMPLES):
        chosen = draw.choices(groups, k=len(groups))
        means.append(sum(g[0] for g in chosen) / sum(g[1] for g in chosen))
    means.sort()
    edge = math.floor(RESAMPLES * 0.025)
    return means[edge], means[-edge - 1]


def score(guesses: list[Guess]) -> Scores:
    def errors(name: str) -> list[int]:
        return [error(g.dates[name], g.milestone.actual_end) for g in guesses]

    def date_gain(method: str, other: str) -> Gain:
        less = [a - b for a, b in zip(errors(method), errors(other), strict=True)]
        sponsors = [g.milestone.cro_id or "" for g in guesses]
        low, high = mean_interval(zip(sponsors, less, strict=True))
        return Gain(method, other, mean(less), low, high, lower_is_better=True)

    scored = [g for g in guesses if g.late is not None]
    rankings = {n: ranking([(g.chances[n], g.late) for g in scored]) for n in CHANCES}

    def ranking_gain(method: str) -> Gain:
        low, high = ranking_interval(
            [(g.milestone.cro_id, g.chances[method], g.chances[DAYS_LEFT], g.late) for g in scored]
        )
        value = rankings[method] - rankings[DAYS_LEFT]
        return Gain(method, DAYS_LEFT, value, low, high, lower_is_better=False)

    return Scores(
        forecasts=len(guesses),
        errors={name: mean(errors(name)) for name in DATES},
        date_gains=[
            date_gain(FULL, PLUS_A_YEAR),
            date_gain(FULL, TRIAL_PLAN),
            date_gain(FINISH_RATE, PLUS_A_YEAR),
        ],
        lateness_scored=len(scored),
        share_late=mean(g.late for g in scored),
        rankings=rankings,
        # The days left are not a chance, so they have no squared error.
        squared={
            n: mean((g.chances[n] - g.late) ** 2 for g in scored) for n in (FULL, FINISH_RATE)
        },
        ranking_gains=[ranking_gain(FINISH_RATE), ranking_gain(FULL)],
    )


def against_never(guesses: list[Guess]) -> Never:
    never = [error(OUTCOMES_TO, g.milestone.actual_end) for g in guesses]
    gains = []
    for method in (FULL, FINISH_RATE):
        less = [
            (g.milestone.cro_id or "", error(g.dates[method], g.milestone.actual_end) - n)
            for g, n in zip(guesses, never, strict=True)
        ]
        low, high = mean_interval(less)
        value = mean(v for _, v in less)
        gains.append(Gain(method, NEVER, value, low, high, lower_is_better=True))
    return Never(mean(never), gains, mean(g.milestone.actual_end is not None for g in guesses))


def run(trials: list[Trial], over: Callable = map) -> Result:
    """``over`` may be a pool's ``map``, to work side by side."""
    stood = {t.number: outcome(t) for t in trials}
    used = (Outcome.FINISHED, Outcome.RUNNING, Outcome.UNKNOWN)
    kept = [t for t in trials if stood[t.number] in used]
    milestones = [milestone(t, stood[t.number]) for t in kept]
    each = len(CUTOFFS)
    made = [
        g for found in over(guesses_at, [milestones] * each, [stood] * each, CUTOFFS) for g in found
    ]
    known = [g for g in made if not g.unknown]
    ended = [g for g in known if g.milestone.actual_end]
    scores = list(over(score, [known, made]))
    return Result(
        stood=Counter(stood.values()),
        sponsors=len({t.sponsor for t in kept}),
        known=scores[0],
        everything=scores[1],
        finished_errors={
            n: mean(abs((g.dates[n] - g.milestone.actual_end).days) for g in ended) for n in DATES
        },
        never=against_never(known),
    )


def portfolio_rankings(seed: int, studies: int = 40) -> tuple[float, float] | None:
    """On a generated portfolio: how the product's model and the days left rank late work."""
    as_of = AS_OF.date()
    with closing(portfolio(seed, studies)) as conn:
        milestones = read_milestones(conn)
    scored = []
    for cutoff in cutoffs(milestones, as_of):
        for f in forecasts_at(milestones, cutoff)[0]:
            planned, ended = f.milestone.planned_end, f.milestone.actual_end
            if f.method != FULL or planned <= cutoff or not (ended or planned < as_of):
                continue
            late = ended > planned if ended else True
            scored.append((f.late_chance, -(planned - cutoff).days, late))
    model = ranking([(a, late) for a, _, late in scored])
    days_left = ranking([(b, late) for _, b, late in scored])
    return None if model is None else (model, days_left)
