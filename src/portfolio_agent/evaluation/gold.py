"""The right answers, worked out from the stored rows in plain Python (M7-REQ-01d).

Nothing here uses the query layer, so a mistake there cannot also be in the answer it
is compared with. Forecasts are the exception: only the forecaster knows its own
answer, and those questions say so.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from statistics import mean
from typing import Any

Row = dict[str, Any]
_DATES = ("planned_start", "planned_end", "actual_end", "last_shipment")


@dataclass(frozen=True)
class Data:
    as_of: date
    studies: dict[str, Row]
    milestones: list[Row]
    samples: dict[str, Row]

    def where(self, **wanted: str) -> list[str]:
        """The IDs of the studies with these values."""
        return sorted(
            key
            for key, study in self.studies.items()
            if all(study[name] == value for name, value in wanted.items())
        )


def read(conn: sqlite3.Connection) -> Data:
    def rows(table: str) -> list[Row]:
        found = [dict(row) for row in conn.execute(f"SELECT * FROM {table}")]
        for row in found:
            for name in _DATES:
                if row.get(name):
                    row[name] = date.fromisoformat(row[name])
        return found

    studies = {row["study_id"]: row for row in rows("current_studies")}
    milestones = [row | {"study": studies[row["study_id"]]} for row in rows("current_milestones")]
    (portfolio,) = [row for row in rows("current_snapshots") if row["kind"] == "portfolio"]
    return Data(
        as_of=date.fromisoformat(portfolio["as_of"]),
        studies=studies,
        milestones=milestones,
        samples={row["study_id"]: row for row in rows("current_sample_counts")},
    )


def of_group(data: Data, column: str, value: str) -> list[Row]:
    return [m for m in data.milestones if m["study"][column] == value]


def overdue(milestones: Iterable[Row], as_of: date) -> dict[str, int]:
    """Days late for each milestone past its planned end and not finished by then."""
    late = {}
    for m in milestones:
        if m["study"]["status"] == "stopped" or not m["planned_end"] or m["planned_end"] >= as_of:
            continue
        open_then = m["actual_end"] > as_of if m["actual_end"] else m["status"] != "complete"
        if open_then:
            late[m["milestone_id"]] = (as_of - m["planned_end"]).days
    return late


def slips(milestones: Iterable[Row], as_of: date) -> dict[str, int]:
    """Days late, or early, for each milestone finished by the date."""
    return {
        m["milestone_id"]: (m["actual_end"] - m["planned_end"]).days
        for m in milestones
        if m["status"] == "complete"
        and m["planned_end"]
        and m["actual_end"]
        and m["actual_end"] <= as_of
    }


def on_time_percent(milestones: list[Row], as_of: date) -> float:
    """Of the milestones due before the date, the share finished by their planned end."""
    due = {m["milestone_id"] for m in milestones if m["planned_end"] and m["planned_end"] < as_of}
    finished = {key: days for key, days in slips(milestones, as_of).items() if key in due}
    whole = len(finished) + len(overdue(milestones, as_of))
    return round(100 * sum(days <= 0 for days in finished.values()) / whole, 1)


def average_slip(milestones: list[Row], as_of: date) -> float:
    return round(mean(slips(milestones, as_of).values()), 1)


def awaiting_analysis(data: Data, column: str, value: str) -> int:
    return sum(
        row["received"] - row["analyzed"]
        for key, row in data.samples.items()
        if data.studies[key][column] == value
    )


def best(
    data: Data, column: str, measure: Callable[[str], float], *, lowest: bool = False
) -> list[str]:
    """The one group with the highest measure. Refuses a tie: it has no one answer."""
    groups = {study[column] for study in data.studies.values()} - {None}
    return first({group: measure(group) for group in groups}, 1, lowest=lowest)


def first(measures: Mapping[str, float], count: int, *, lowest: bool = False) -> list[str]:
    ranked = sorted(measures, key=lambda key: measures[key], reverse=not lowest)
    if measures[ranked[count - 1]] == measures[ranked[count]]:
        raise ValueError(f"{ranked[count - 1]} and {ranked[count]} are tied")
    return sorted(ranked[:count])
