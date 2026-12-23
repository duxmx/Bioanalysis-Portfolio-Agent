"""Connector failures, by what the caller can do about them (M1-REQ-01d).

Every error names the source system and the operation. ``retryable`` tells
the caller whether trying again later could help; it never means "this module
will retry".

Messages carry what the system said about the failure, cut short, and never a
header, a request body or a credential.

Adapted from Countersign's ``src/countersign/connectors/errors.py``.
Countersign's ``OutcomeUnknown`` is deliberately absent: it exists for a call
that changes something and fails without saying whether the change landed, and
nothing in this project changes anything (ADR-0001). The read-only rule shows
up here as an error class that has no reason to exist.
"""

from __future__ import annotations

from typing import ClassVar

_MAX_DETAIL = 200


class ConnectorError(Exception):
    retryable: ClassVar[bool] = False

    def __init__(self, source: str, operation: str, detail: str) -> None:
        self.source = source
        self.operation = operation
        self.detail = detail[:_MAX_DETAIL]
        super().__init__(f"{source} {operation}: {self.detail}")


class ConnectorUnavailable(ConnectorError):
    """Transient failures used up the attempts. Try again later, after
    ``retry_after`` seconds when the system said."""

    retryable = True

    def __init__(
        self, source: str, operation: str, detail: str, *, retry_after: float | None = None
    ) -> None:
        super().__init__(source, operation, detail)
        self.retry_after = retry_after


class ConnectorRejected(ConnectorError):
    """The system refused the request: wrong credentials, no permission, no
    such record, invalid input. Repeating it will get the same answer."""

    def __init__(self, source: str, operation: str, detail: str, *, status: int) -> None:
        super().__init__(source, operation, f"HTTP {status}: {detail}")
        self.status = status


class UnexpectedResponse(ConnectorError):
    """The system answered, but not in the documented shape."""
