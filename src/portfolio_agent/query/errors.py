"""Errors a question can end in, worded for whoever asked it.

From M5 the reader is a model as often as a person, so each message says what
would work instead. An error is the honest answer to a misspelled filter: an
empty list would read as a fact about the portfolio.
"""

from __future__ import annotations

from collections.abc import Iterable


class QueryError(Exception):
    """Base class for a question that cannot be answered as asked."""


class StoreNotReadyError(QueryError):
    """There is no store, it is empty, or its schema is not this code's."""


class UnknownValueError(QueryError):
    """A filter names something the store does not have."""

    def __init__(self, field: str, value: str, valid: Iterable[str]) -> None:
        self.field = field
        self.valid = sorted(valid)
        super().__init__(f"unknown {field} {value!r}; valid values: {', '.join(self.valid)}")


class DateNotCoveredError(QueryError):
    """The question is about a date before the data begins or after it ends."""

    def __init__(self, asked: str, first: str, last: str) -> None:
        super().__init__(
            f"the data covers {first} to {last} and says nothing about {asked};"
            " ask about a date in that range"
        )


class MismatchError(QueryError):
    """Two filters name things that do not belong together.

    An empty result would read as "nothing is wrong there".
    """
