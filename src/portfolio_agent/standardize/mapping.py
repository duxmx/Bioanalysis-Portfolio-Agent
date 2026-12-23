"""One raw value in, one standard value out, or None (M2-REQ-02, M2-REQ-05a).

Pure functions. None always means "not mapped"; the pipeline decides whether
that is a missing value or an unknown one, and reports it either way.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import UTC, date, datetime

_STUDY_ID = re.compile(r"ST-?(\d{1,4})")


def tidy(raw: str | None) -> str | None:
    """Collapse whitespace; an empty value is a missing one."""
    return " ".join((raw or "").split()) or None


def look_up(raw: str | None, table: Mapping[str, str]) -> str | None:
    """The table's value for ``raw``, matched exactly once whitespace is tidy.

    Case is not folded: a spelling that differs only in case is still a
    spelling a person has to agree to (ADR-0005).
    """
    value = tidy(raw)
    return None if value is None else table.get(value)


def study_key(raw: str | None) -> str | None:
    """The join key both systems share: ``ST-`` and at least three digits.

    Only case, whitespace and the hyphen vary. Anything else is not this kind
    of ID, and is not made into one.
    """
    match = _STUDY_ID.fullmatch("".join((raw or "").split()).upper())
    return f"ST-{int(match.group(1)):03d}" if match else None


def day(moment: datetime | date | None) -> str | None:
    """An ISO date. The two systems emit datetimes and dates; days are what
    the portfolio is planned in. A datetime without an offset is read as UTC."""
    if isinstance(moment, datetime):
        aware = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
        return aware.astimezone(UTC).date().isoformat()
    return None if moment is None else moment.isoformat()
