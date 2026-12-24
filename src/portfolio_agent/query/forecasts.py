"""``forecast_slip``: which open milestones are likely to finish late.

The arithmetic is here and not in SQL, but the rule is the same one: the
number is computed before the model that answers questions sees it (ADR-0002).
"""

from __future__ import annotations

import math
import sqlite3
from datetime import date, timedelta
from itertools import groupby
from typing import Annotated

from pydantic import Field

from portfolio_agent.forecast.backtest import predict
from portfolio_agent.forecast.history import Known, State, known_on, read_milestones
from portfolio_agent.forecast.model import (
    Effect,
    Model,
    examples,
    fit,
    is_stalled,
    longest_finished,
)
from portfolio_agent.query.connection import one_state
from portfolio_agent.query.errors import MismatchError, StoreNotReadyError, UnknownValueError
from portfolio_agent.query.models import Result
from portfolio_agent.query.queries import (
    check_study_cro,
    checked,
    data_date,
    find_cro,
    find_study,
)

# More than any portfolio here holds open, so that a person can ask for them all.
MOST = 1000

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
    pair_effect: EffectEvidence = Field(
        description="What is particular to this CRO on this type, beyond the other two effects."
    )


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
    already_overdue: bool
    stalled: bool = Field(
        description="Under way for longer, against its plan, than anything that has finished."
        " No date is predicted, because history says nothing about it. Someone should ask."
    )
    stalled_reason: str | None
    predicted_end: date | None
    range_low: date | None = Field(description="The range is the middle half of likely outcomes.")
    range_high: date | None
    predicted_slip_days: int | None
    late_chance: float | None = Field(
        description="Chance of finishing after planned_end, 0 to 1. It is 1 when already_overdue,"
        " which is a fact and not a prediction. Empty when stalled and not yet due."
    )
    evidence: Evidence


class NotForecast(Result):
    milestone_id: str
    study_id: str
    reason: str


class SlipForecasts(Result):
    as_of: date
    trained_on_finished: int
    trained_on_under_way: int
    count: int = Field(description="Every open milestone that matches, shown here or not.")
    stalled_count: int = Field(description="Of count, how many look stalled.")
    overdue_count: int = Field(description="Of count, how many are past their planned end.")
    shown: int
    more: str | None = Field(description="Set when the list is cut short. Empty when it is whole.")
    forecasts: list[SlipForecast]
    not_forecast_count: int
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


def _forecast(
    model: Model,
    item: Known,
    as_of: date,
    *,
    dates: tuple[date, date, date] | None = None,
    late_chance: float | None = None,
    stalled_reason: str | None = None,
) -> SlipForecast:
    """One milestone's forecast, or its place in the list without one."""
    m = item.milestone
    assert m.planned_end is not None and m.planned_days is not None
    overdue = m.planned_end < as_of
    low, middle, high = dates or (None, None, None)
    return SlipForecast(
        milestone_id=m.milestone_id,
        study_id=m.study_id,
        study_status=m.study_status,
        cro_id=m.cro_id,
        cro=m.cro,
        kind=m.kind,
        state=item.state,
        planned_end=m.planned_end,
        already_overdue=overdue,
        stalled=stalled_reason is not None,
        stalled_reason=stalled_reason,
        predicted_end=middle,
        range_low=low,
        range_high=high,
        predicted_slip_days=(middle - m.planned_end).days if middle else None,
        late_chance=1.0 if overdue else late_chance,
        evidence=Evidence(
            planned_days=m.planned_days,
            days_so_far=item.days if item.state is State.UNDER_WAY else 0,
            typical_multiple_of_plan=round(math.exp(model.center(m.cro_id, m.kind)), 2),
            cro_effect=_effect(model.cro_effect(m.cro_id)),
            kind_effect=_effect(model.kind_effect(m.kind)),
            pair_effect=_effect(model.pair_effect(m.cro_id, m.kind)),
        ),
    )


def _forecast_study(model: Model, chain: list[Known], as_of: date) -> list[SlipForecast]:
    dates = zip(*(_finishes(model, chain, as_of, q) for q in (0.25, 0.5, 0.75)), strict=True)
    paths = [_finishes(model, chain, as_of, level) for level in _LEVELS]
    found = []
    for i, (item, own) in enumerate(zip(chain, dates, strict=True)):
        planned_end = item.milestone.planned_end
        assert planned_end is not None
        chance = round(sum(p[i] > planned_end for p in paths) / len(paths), 2)
        found.append(_forecast(model, item, as_of, dates=own, late_chance=chance))
    return found


@checked
def forecast_slip(
    conn: sqlite3.Connection,
    *,
    study_id: str | None = None,
    milestone_id: str | None = None,
    cro: str | None = None,
    include_overdue: bool = True,
    limit: Annotated[int, Field(ge=1, le=MOST)] = 10,
) -> SlipForecasts:
    """Predicted finish and chance of being late. Stalled work first, then by risk.

    The counts cover everything that matches, and the lists stop at ``limit``.
    """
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
        if milestone_id is not None and chosen_study not in (
            None,
            own_study := everything[milestone_id]["study_id"],
        ):
            raise MismatchError(
                f"milestone {milestone_id} belongs to study {own_study}, not to {chosen_study}"
            )
        if chosen_cro is not None:
            study = chosen_study if milestone_id is None else everything[milestone_id]["study_id"]
            if study is not None:
                check_study_cro(conn, study, chosen_cro)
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
    longest = longest_finished(known)
    assert longest is not None

    forecasts: dict[str, SlipForecast] = {}
    reasons: dict[str, str] = {}
    open_items = [k for k in known if k.state is not State.FINISHED]
    for _, study in groupby(open_items, key=lambda k: k.milestone.study_id):
        chain = list(study)
        usable = next((i for i, k in enumerate(chain) if not k.milestone.planned_days), len(chain))
        if usable and is_stalled(chain[0], longest):
            first = chain[0].milestone
            assert first.planned_days is not None
            why = (
                f"it has taken {chain[0].days / first.planned_days:.1f} times its planned"
                f" {first.planned_days} days, and no finished milestone took more than"
                f" {longest:.1f} times its plan"
            )
            forecasts[first.milestone_id] = _forecast(model, chain[0], as_of, stalled_reason=why)
            for item in chain[1:]:
                reasons[item.milestone.milestone_id] = (
                    f"it waits on {first.milestone_id}, which looks stalled"
                )
            continue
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
            if include_overdue or not forecasts[name].already_overdue:
                chosen.append(forecasts[name])
        elif (why := reason(row)) is not None:
            missing.append(NotForecast(milestone_id=name, study_id=row["study_id"], reason=why))
    chosen.sort(
        key=lambda f: (
            not f.stalled,
            -(f.late_chance or 0),
            -(f.predicted_slip_days or 0),
            f.milestone_id,
        )
    )

    more = None
    if len(chosen) > limit:
        more = (
            f"These are the {limit} highest risks of {len(chosen)}. {len(chosen) - limit} more"
            " exist. Raise limit, or choose a study or a CRO."
        )
    finished = sum(e.finished for e in training)
    return SlipForecasts(
        as_of=as_of,
        trained_on_finished=finished,
        trained_on_under_way=len(training) - finished,
        count=len(chosen),
        stalled_count=sum(f.stalled for f in chosen),
        overdue_count=sum(f.already_overdue for f in chosen),
        shown=min(limit, len(chosen)),
        more=more,
        forecasts=chosen[:limit],
        not_forecast_count=len(missing),
        not_forecast=missing[:limit],
    )
