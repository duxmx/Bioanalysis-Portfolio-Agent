"""What was known about each milestone on a given date.

Everything the forecaster learns from or predicts passes through ``known_on``,
so a backtest and a live forecast cannot disagree about what counts as known.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from itertools import groupby


class State(StrEnum):
    FINISHED = "finished"
    UNDER_WAY = "under_way"
    # Its planned start has passed, but an earlier milestone is unfinished.
    WAITING = "waiting"
    NOT_STARTED = "not_started"


@dataclass(frozen=True)
class Milestone:
    milestone_id: str
    study_id: str
    study_status: str | None
    cro_id: str | None
    cro: str | None
    kind: str | None
    planned_start: date | None
    planned_end: date | None
    actual_end: date | None

    @property
    def planned_days(self) -> int | None:
        """Planned duration, or None when the plan cannot be used."""
        if self.planned_start is None or self.planned_end is None:
            return None
        days = (self.planned_end - self.planned_start).days
        return days if days > 0 else None


@dataclass(frozen=True)
class Known:
    milestone: Milestone
    state: State
    # Days from the planned start to the finish, or to the date asked about.
    days: int


def _day(value: str | None) -> date | None:
    return None if value is None else date.fromisoformat(value)


def read_milestones(conn: sqlite3.Connection) -> list[Milestone]:
    """Every milestone with a usable outcome, in study order.

    One marked complete with no end date, or dated but not marked complete,
    contradicts itself. It is a quality issue and says nothing about duration.
    """
    rows = conn.execute(
        "SELECT mi.milestone_id, mi.study_id, s.status AS study_status, s.cro_id,"
        " c.canonical_name AS cro, mi.kind, mi.planned_start, mi.planned_end, mi.actual_end"
        " FROM current_milestones mi JOIN current_studies s USING (study_id)"
        " LEFT JOIN cros c USING (cro_id)"
        " WHERE (mi.status IS 'complete') = (mi.actual_end IS NOT NULL)"
        " ORDER BY mi.study_id, mi.planned_start, mi.planned_end, mi.milestone_id"
    )
    return [
        Milestone(
            **{
                **dict(row),
                "planned_start": _day(row["planned_start"]),
                "planned_end": _day(row["planned_end"]),
                "actual_end": _day(row["actual_end"]),
            }
        )
        for row in rows
    ]


def known_on(milestones: Iterable[Milestone], on: date) -> list[Known]:
    """Each milestone as it stood at the end of ``on``.

    A milestone planned to start later is returned as not started, and a
    backtest must ignore it: its planned start is the day the one before it
    finished, which nobody knew yet.

    Assumes a study's milestones run one after another. The source records no
    dependencies, and no actual start.
    """
    known = []
    for _, study in groupby(milestones, key=lambda m: m.study_id):
        blocked = False
        for milestone in study:
            start, end = milestone.planned_start, milestone.actual_end
            if start is None:
                continue
            if end is not None and end <= on:
                known.append(Known(milestone, State.FINISHED, (end - start).days))
            elif start > on:
                known.append(Known(milestone, State.NOT_STARTED, 0))
                blocked = True
            else:
                state = State.WAITING if blocked else State.UNDER_WAY
                known.append(Known(milestone, state, (on - start).days))
                blocked = True
    return known
