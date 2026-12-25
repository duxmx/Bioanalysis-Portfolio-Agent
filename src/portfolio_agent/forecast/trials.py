"""The forecaster on public trial records (M10, ADR-0014).

The plan as of November 2022 against what the registry said later. The rules were written
before any outcome was fetched (``specs/m10-real-records/design.md``). The model is the
one ``forecast_slip`` uses, with the same settings, and nothing here changes it.

Reads a committed extract. It is never loaded into the store.
"""

from __future__ import annotations

import calendar
import csv
import math
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import astuple, dataclass, fields, replace
from datetime import date, timedelta
from enum import StrEnum
from itertools import groupby
from pathlib import Path
from statistics import mean, median

from portfolio_agent.forecast.backtest import (
    FULL,
    LATE_SHARE,
    Forecast,
    Score,
    late_chance,
    late_share,
    predict,
    ranking,
    score,
)
from portfolio_agent.forecast.history import Milestone, State, known_on
from portfolio_agent.forecast.model import examples, fit, is_stalled, longest_finished

OUTCOMES_TO = date(2026, 9, 1)
CUTOFFS = tuple(
    date(year, month, 1)
    for year in (2024, 2025, 2026)
    for month in (1, 4, 7, 10)
    if date(2024, 4, 1) <= date(year, month, 1) <= date(2026, 4, 1)
)
UPDATED_WITHIN = timedelta(days=365)
RESAMPLES = 2_000
SEED = 20_231_001

PLAN = "the plan as of November 2022"
USUAL_DELAY = "plus the usual delay"
USUAL_OVERRUN = "times the usual overrun"
METHODS = (PLAN, USUAL_DELAY, USUAL_OVERRUN, FULL)

PHASES = ("Phase 1", "Phase 1/Phase 2", "Phase 2", "Phase 2/Phase 3", "Phase 3")
OPEN = ("Recruiting", "Active, not recruiting", "Enrolling by invitation")
STOPPED = ("TERMINATED", "WITHDRAWN", "SUSPENDED")


class Outcome(StrEnum):
    FINISHED = "finished"
    RUNNING = "running"
    # Its estimated end has passed, and nobody has said that it ended.
    UNKNOWN = "unknown"
    TERMINATED = "terminated"
    # Withdrawn, suspended, or terminated without a date.
    STOPPED = "stopped"
    UNUSABLE = "unusable"


@dataclass(frozen=True)
class Plan:
    """A trial as the registry had it in November 2022."""

    number: str
    # A number and not a name (ADR-0014).
    sponsor: int
    phase: str
    start: date
    planned_end: date


@dataclass(frozen=True)
class Trial(Plan):
    """The same trial, with its record on the day the outcomes were read."""

    # The registry's word, or empty if the record is gone.
    status: str
    end: date | None
    end_is_actual: bool


def day(text: str) -> date | None:
    """A registry date. One given as a month becomes its last day, as AACT does."""
    parts = [int(p) for p in text.split("-")] if text else []
    if len(parts) == 2:
        return date(*parts, calendar.monthrange(*parts)[1])
    return date(*parts) if len(parts) == 3 else None


def copied_on(rows: Iterable[Mapping[str, str]]) -> date:
    """The date of a copy of the registry: the latest update in it."""
    return max(d for row in rows if (d := day(row["last_update_posted_date"])))


def select(
    rows: Iterable[Mapping[str, str]], copied: date, *, industry: bool = True
) -> tuple[list[Plan], Counter[str]]:
    """The trials to test on, from the 2022 copy alone, and why others are not.

    ``industry=False`` gives the second set: every sponsor not classed as industry (M11).

    The reasons are counted in order, so each trial is counted once.
    """
    chosen: list[tuple[str, str, str, date, date]] = []
    left_out: Counter[str] = Counter()
    for row in rows:
        start, end = day(row["start_date"]), day(row["primary_completion_date"])
        updated = day(row["last_update_posted_date"])
        if row["study_type"] != "Interventional" or row["phase"] not in PHASES:
            reason = "not an interventional trial in phase 1 to 3"
        elif (row["source_class"] == "INDUSTRY") is not industry:
            reason = f"sponsor {'not ' if industry else ''}classed as industry"
        elif row["overall_status"] not in OPEN:
            reason = "not open"
        elif start is None or start > copied:
            reason = "not started, or no start date"
        elif end is None or row["primary_completion_date_type"] not in ("Anticipated", "Estimated"):
            reason = "no anticipated completion date"
        elif end <= copied:
            reason = "anticipated completion date already passed"
        elif updated is None or updated < copied - UPDATED_WITHIN:
            reason = "not updated in the 12 months before"
        else:
            chosen.append((row["nct_id"], row["source"], row["phase"], start, end))
            continue
        left_out[reason] += 1
    # Numbered in an order that says nothing about the sponsor: its first registry number.
    sponsors: dict[str, int] = {}
    plans = [
        Plan(number, sponsors.setdefault(sponsor, len(sponsors) + 1), phase, start, end)
        for number, sponsor, phase, start, end in sorted(chosen)
    ]
    return plans, left_out


def with_outcome(plan: Plan, record: Mapping[str, object] | None) -> Trial:
    """The trial with what its record says now: the registry's ``statusModule``."""
    record = record or {}
    end = record.get("primaryCompletionDateStruct") or {}
    return Trial(
        *astuple(plan),
        status=str(record.get("overallStatus", "")),
        end=day(end.get("date", "")),
        end_is_actual=end.get("type") == "ACTUAL",
    )


def write(trials: Iterable[Trial], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        lines = csv.writer(file, lineterminator="\n")
        lines.writerow(f.name for f in fields(Trial))
        for t in trials:
            lines.writerow(["" if v is None else int(v) if v is True or v is False else v
                            for v in astuple(t)])  # fmt: skip


def read(path: Path) -> list[Trial]:
    with path.open(encoding="utf-8", newline="") as file:
        return [
            Trial(
                number=row["number"],
                sponsor=int(row["sponsor"]),
                phase=row["phase"],
                start=date.fromisoformat(row["start"]),
                planned_end=date.fromisoformat(row["planned_end"]),
                status=row["status"],
                end=date.fromisoformat(row["end"]) if row["end"] else None,
                end_is_actual=row["end_is_actual"] == "1",
            )
            for row in csv.DictReader(file)
        ]


def outcome(trial: Trial) -> Outcome:
    """How it stood on ``OUTCOMES_TO``, by the table in the design."""
    if trial.status in STOPPED:
        dated = trial.status == "TERMINATED" and trial.end and trial.end_is_actual
        return Outcome.TERMINATED if dated and trial.end >= trial.start else Outcome.STOPPED
    if trial.end is None or trial.end < trial.start:
        return Outcome.UNUSABLE
    if trial.end > OUTCOMES_TO:
        return Outcome.RUNNING
    return Outcome.FINISHED if trial.end_is_actual else Outcome.UNKNOWN


def milestone(trial: Trial, stood: Outcome) -> Milestone:
    ended = stood in (Outcome.FINISHED, Outcome.TERMINATED)
    return Milestone(
        milestone_id=trial.number,
        study_id=trial.number,
        study_status=None,
        cro_id=f"S{trial.sponsor}",
        cro=None,
        kind=trial.phase,
        planned_start=trial.start,
        planned_end=trial.planned_end,
        # One that was terminated later was still running then.
        actual_end=trial.end if ended and trial.end <= OUTCOMES_TO else None,
    )


def forecasts_at(
    milestones: list[Milestone], cutoff: date
) -> tuple[list[Forecast], list[Milestone]]:
    """Every method's forecasts at ``cutoff``, and the trials left out as stalled."""
    known = [k for k in known_on(milestones, cutoff) if k.state is not State.NOT_STARTED]
    longest = longest_finished(known)
    learned = examples(known)
    model = fit(learned)
    overrun = fit(replace(e, cro_id=None, kind=None) for e in learned)
    finished = [k.milestone for k in known if k.state is State.FINISHED]
    delay = round(median((m.actual_end - m.planned_end).days for m in finished))
    share = late_share(known)
    tomorrow = cutoff + timedelta(days=1)

    found, stalled = [], []
    for item in known:
        m = item.milestone
        if item.state is not State.UNDER_WAY:
            continue
        if is_stalled(item, longest):
            stalled.append(m)
            continue
        found.append(Forecast(cutoff, m, PLAN, max(m.planned_end, tomorrow)))
        later = m.planned_end + timedelta(days=delay)
        found.append(Forecast(cutoff, m, USUAL_DELAY, max(later, tomorrow)))
        found.append(Forecast(cutoff, m, USUAL_OVERRUN, predict(overrun, item, cutoff, 0.5)))
        found.append(Forecast(cutoff, m, LATE_SHARE, late_chance=share))
        low, middle, high = (predict(model, item, cutoff, q) for q in (0.25, 0.5, 0.75))
        chance = late_chance(model, item, cutoff)
        found.append(Forecast(cutoff, m, FULL, middle, low, high, chance))
    return found, stalled


@dataclass(frozen=True)
class Difference:
    """The model's mean error less another method's, in days. Below zero is better."""

    other: str
    days: float
    low: float
    high: float

    @property
    def verdict(self) -> str:
        if self.high < 0:
            return "the model is better"
        return "the model is worse" if self.low > 0 else "not told apart"


@dataclass(frozen=True)
class Result:
    stood: Counter[Outcome]
    sponsors: int
    # Forecasts, once for each cutoff, by how the trial stood in the end.
    forecasts: Counter[Outcome]
    stalled: int
    finished_by_first: int
    scores: dict[str, Score]
    median_errors: dict[str, float]
    differences: list[Difference]
    # The lateness score and the ranking, with unknown trials counted as late.
    lateness_scored: int
    if_late: dict[str, tuple[float | None, float | None]]
    if_late_scored: int


def _errors(forecasts: Iterable[Forecast]) -> dict[tuple[str, date], tuple[str, int]]:
    return {
        (f.milestone.milestone_id, f.cutoff): (
            f.milestone.cro_id or "",
            abs((f.milestone.actual_end - f.predicted).days),
        )
        for f in forecasts
        if f.predicted and f.milestone.actual_end
    }


def difference(model: list[Forecast], other: list[Forecast], name: str) -> Difference:
    """With a 95% interval from resampling whole sponsors."""
    ours, theirs = _errors(model), _errors(other)
    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for key, (sponsor, error) in ours.items():
        totals[sponsor][0] += error - theirs[key][1]
        totals[sponsor][1] += 1
    groups = [totals[s] for s in sorted(totals)]

    def average(chosen: Iterable[list[int]]) -> float:
        chosen = list(chosen)
        return sum(g[0] for g in chosen) / sum(g[1] for g in chosen)

    draw = random.Random(SEED)
    means = sorted(average(draw.choices(groups, k=len(groups))) for _ in range(RESAMPLES))
    edge = math.floor(RESAMPLES * 0.025)
    return Difference(name, average(groups), means[edge], means[-edge - 1])


def run(
    trials: list[Trial],
    *,
    terminated_as_finished: bool = False,
    progress: Callable[[date], None] = lambda _: None,
) -> Result:
    """The backtest of the design, over an extract."""
    stood = {t.number: outcome(t) for t in trials}
    used = {Outcome.FINISHED, Outcome.RUNNING, Outcome.UNKNOWN}
    if terminated_as_finished:
        used.add(Outcome.TERMINATED)
    kept = [t for t in trials if stood[t.number] in used]
    milestones = [milestone(t, stood[t.number]) for t in kept]

    made: list[Forecast] = []
    stalled = 0
    for cutoff in CUTOFFS:
        progress(cutoff)
        forecasts, left_out = forecasts_at(milestones, cutoff)
        made += forecasts
        stalled += len(left_out)

    by_method = {name: list(group) for name, group in groupby(
        sorted(made, key=lambda f: f.method), key=lambda f: f.method)}  # fmt: skip
    settled = {
        name: [f for f in forecasts if stood[f.milestone.milestone_id] is not Outcome.UNKNOWN]
        for name, forecasts in by_method.items()
    }
    scores = {name: score(name, forecasts, OUTCOMES_TO) for name, forecasts in settled.items()}

    def chances(name: str) -> list[tuple[float, bool]]:
        """As ``score`` counts them, and every unknown trial as late."""
        pairs = []
        for f in by_method[name]:
            planned, ended = f.milestone.planned_end, f.milestone.actual_end
            if planned <= f.cutoff:
                continue
            if stood[f.milestone.milestone_id] is Outcome.UNKNOWN:
                pairs.append((f.late_chance, True))
            elif ended:
                pairs.append((f.late_chance, ended > planned))
            elif planned < OUTCOMES_TO:
                pairs.append((f.late_chance, True))
        return pairs

    if_late = {name: chances(name) for name in (LATE_SHARE, FULL)}
    unknown = [
        f
        for f in by_method[FULL]
        if stood[f.milestone.milestone_id] is Outcome.UNKNOWN and f.milestone.planned_end > f.cutoff
    ]
    return Result(
        stood=Counter(stood.values()),
        sponsors=len({t.sponsor for t in kept}),
        forecasts=Counter(stood[f.milestone.milestone_id] for f in by_method[FULL]),
        stalled=stalled,
        finished_by_first=sum(
            bool(m.actual_end and m.actual_end <= CUTOFFS[0]) for m in milestones
        ),
        scores=scores,
        median_errors={
            name: median(error for _, error in _errors(settled[name]).values()) for name in METHODS
        },
        differences=[
            difference(settled[FULL], settled[name], name) for name in METHODS if name != FULL
        ],
        lateness_scored=len(if_late[FULL]) - len(unknown),
        if_late={
            name: (mean((c - late) ** 2 for c, late in pairs), ranking(pairs))
            for name, pairs in if_late.items()
        },
        if_late_scored=len(if_late[FULL]),
    )
