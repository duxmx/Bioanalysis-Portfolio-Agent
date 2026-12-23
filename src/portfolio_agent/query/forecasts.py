"""``forecast_slip``: which open milestones are likely to finish late.

The arithmetic is here and not in SQL, but the rule is the same one: the
number is computed before the model that answers questions sees it (ADR-0002).
"""

from __future__ import annotations

import math
import sqlite3
from datetime import date, timedelta
from itertools import groupby

from pydantic import Field

from portfolio_agent.forecast.backtest import predict
from portfolio_agent.forecast.history import Known, State, known_on, read_milestones
from portfolio_agent.forecast.model import Effect, Model, examples, fit
from portfolio_agent.query.connection import one_state
from portfolio_agent.query.errors import StoreNotReadyError, UnknownValueError
from portfolio_agent.query.models import Result
from portfolio_agent.query.queries import checked, data_date, find_cro, find_study

_LEVELS = [(i + 0.5) / 200 for i in range(200)]


class EffectEvidence(Result):
    multiplier: float = Field(description="1.1 means 10 per cent longer than average.")
    finished: int = Field(description="Finished milestones this rests on.")
    under_way: int = Field(description="Unfinished ones, used as 'at least this long'.")


class Evidence(Result):
    planned_days: int
    days_so_far: int
    typical_multiple_of_plan: float = Field(
        description="Usual actual duration divided by planned duration, for this CRO and type."
    )
    cro_effect: EffectEvidence
    kind_effect: EffectEvidence


class SlipForecast(Result):
    milestone_id: str
    study_id: str
    study_status: str | None = Field(
        description="If on_hold, the forecast assumes work resumes now, so expect later."
    )
    cro_id: str | None
    cro: str | None
    kind: str | None
    state: State = Field(
        description="under_way, waiting on an earlier milestone, or not_started."
        " The backtest covers only those under way."
    )
    planned_end: date
    predicted_end: date
    range_low: date = Field(description="The range is the middle half of likely outcomes.")
    range_high: date
    predicted_slip_days: int
    late_chance: float = Field(description="Chance of finishing after planned_end, 0 to 1.")
    evidence: Evidence


class NotForecast(Result):
    milestone_id: str
    study_id: str
    reason: str


class SlipForecasts(Result):
    as_of: date
    trained_on_finished: int
    trained_on_under_way: int
    count: int
    forecasts: list[SlipForecast]
    not_forecast: list[NotForecast]


def _effect(effect: Effect) -> EffectEvidence:
    return EffectEvidence(
        multiplier=round(effect.multiplier, 2),
        finished=effect.finished,
        under_way=effect.under_way,
    )


def _finishes(model: Model, chain: list[Known], as_of: date, quantile: float) -> list[date]:
    """When each of a study's open milestones finishes, at one quantile.

    One quantile runs through the whole study, so a study that goes badly
    goes badly throughout (specs/m4-forecasting/design.md).
    """
    finishes: list[date] = []
    for item in chain:
        milestone = item.milestone
        if item.state is State.UNDER_WAY:
            finishes.append(predict(model, item, as_of, quantile))
            continue
        assert milestone.planned_start is not None and milestone.planned_days is not None
        start = max([milestone.planned_start, *finishes[-1:]])
        days = model.days(milestone.cro_id, milestone.kind, milestone.planned_days, quantile)
        finishes.append(start + timedelta(days=max(1, round(days))))
    return finishes


def _forecast_study(model: Model, chain: list[Known], as_of: date) -> list[SlipForecast]:
    low, middle, high = (_finishes(model, chain, as_of, q) for q in (0.25, 0.5, 0.75))
    paths = [_finishes(model, chain, as_of, level) for level in _LEVELS]
    found = []
    for i, item in enumerate(chain):
        m = item.milestone
        assert m.planned_end is not None and m.planned_days is not None
        so_far = item.days if item.state is State.UNDER_WAY else 0
        found.append(
            SlipForecast(
                milestone_id=m.milestone_id,
                study_id=m.study_id,
                study_status=m.study_status,
                cro_id=m.cro_id,
                cro=m.cro,
                kind=m.kind,
                state=item.state,
                planned_end=m.planned_end,
                predicted_end=middle[i],
                range_low=low[i],
                range_high=high[i],
                predicted_slip_days=(middle[i] - m.planned_end).days,
                late_chance=round(sum(p[i] > m.planned_end for p in paths) / len(paths), 2),
                evidence=Evidence(
                    planned_days=m.planned_days,
                    days_so_far=so_far,
                    typical_multiple_of_plan=round(math.exp(model.center(m.cro_id, m.kind)), 2),
                    cro_effect=_effect(model.cro_effect(m.cro_id)),
                    kind_effect=_effect(model.kind_effect(m.kind)),
                ),
            )
        )
    return found


@checked
def forecast_slip(
    conn: sqlite3.Connection,
    *,
    study_id: str | None = None,
    milestone_id: str | None = None,
    cro: str | None = None,
) -> SlipForecasts:
    """Predicted finish and chance of being late, most likely to slip first."""
    with one_state(conn):
        as_of = data_date(conn)
        chosen_study = None if study_id is None else find_study(conn, study_id)
        chosen_cro = None if cro is None else find_cro(conn, cro)
        everything = {
            row["milestone_id"]: dict(row)
            for row in conn.execute(
                "SELECT mi.milestone_id, mi.study_id, mi.status, mi.actual_end, s.cro_id,"
                " s.status AS study_status FROM current_milestones mi"
                " JOIN current_studies s USING (study_id) ORDER BY mi.milestone_id"
            )
        }
        if milestone_id is not None and milestone_id not in everything:
            raise UnknownValueError("milestone", milestone_id, everything)
        milestones = read_milestones(conn)

    # An unfinished milestone in a stopped study will never finish, so it says
    # nothing about how long the work takes (as for overdue, M3).
    known = [
        k
        for k in known_on(milestones, as_of)
        if k.state is State.FINISHED or k.milestone.study_status != "stopped"
    ]
    training = examples(known)
    if not any(e.finished for e in training):
        raise StoreNotReadyError("no finished milestones to learn from, so nothing to forecast")
    model = fit(training)

    forecasts: dict[str, SlipForecast] = {}
    reasons: dict[str, str] = {}
    open_items = [k for k in known if k.state is not State.FINISHED]
    for _, study in groupby(open_items, key=lambda k: k.milestone.study_id):
        chain = list(study)
        usable = next((i for i, k in enumerate(chain) if not k.milestone.planned_days), len(chain))
        for item in chain[usable:]:
            reasons[item.milestone.milestone_id] = (
                "an earlier milestone in the study cannot be forecast"
                if item.milestone.planned_days
                else "its planned dates are missing or contradictory"
            )
        for forecast in _forecast_study(model, chain[:usable], as_of):
            forecasts[forecast.milestone_id] = forecast

    def reason(row: dict[str, object]) -> str | None:
        """Why there is no forecast. None for finished work nobody asked about."""
        if (row["status"] == "complete") != (row["actual_end"] is not None):
            return "its status and its end date contradict each other"
        if row["status"] == "complete":
            return "it is already finished" if milestone_id is not None else None
        if row["study_status"] == "stopped":
            return "its study is stopped"
        return reasons.get(str(row["milestone_id"]), "it has no planned start")

    chosen, missing = [], []
    for name, row in everything.items():
        if (
            (chosen_study is not None and row["study_id"] != chosen_study)
            or (chosen_cro is not None and row["cro_id"] != chosen_cro)
            or (milestone_id is not None and name != milestone_id)
        ):
            continue
        if name in forecasts:
            chosen.append(forecasts[name])
        elif (why := reason(row)) is not None:
            missing.append(NotForecast(milestone_id=name, study_id=row["study_id"], reason=why))
    chosen.sort(key=lambda f: (-f.late_chance, -f.predicted_slip_days, f.milestone_id))

    finished = sum(e.finished for e in training)
    return SlipForecasts(
        as_of=as_of,
        trained_on_finished=finished,
        trained_on_under_way=len(training) - finished,
        count=len(chosen),
        forecasts=chosen,
        not_forecast=missing,
    )
