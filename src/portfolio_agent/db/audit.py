"""The audit log: who loaded what, and when.

Append-only (ADR-0004). This module only inserts and reads; the database
triggers in migration 0001 reject any UPDATE or DELETE, so the rule holds
even for code that does not go through here. A mistake is corrected by
appending a new entry, never by editing an old one.

Adapted from Countersign's ``src/countersign/db/audit.py`` and the
``AuditEntry`` row type in its ``db/models.py``.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any

from portfolio_agent.db.connection import utc_now


@dataclass(frozen=True)
class AuditEntry:
    id: int
    occurred_at: str
    actor: str
    action: str
    entity_type: str
    entity_id: int
    detail: dict[str, Any]

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> AuditEntry:
        return cls(**{**dict(row), "detail": json.loads(row["detail"])})


def append_audit(
    conn: sqlite3.Connection,
    *,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: int,
    detail: dict[str, Any] | None = None,
) -> AuditEntry:
    """Record one event and return it.

    Callers that change state call this inside the same ``transaction()`` as
    the change, so the two commit or roll back together (M2-REQ-06b).
    """
    row = conn.execute(
        "INSERT INTO audit_log (occurred_at, actor, action, entity_type, entity_id, detail)"
        " VALUES (?, ?, ?, ?, ?, ?) RETURNING *",
        (utc_now(), actor, action, entity_type, entity_id, json.dumps(detail or {})),
    ).fetchone()
    return AuditEntry.from_row(row)


def list_audit(conn: sqlite3.Connection) -> list[AuditEntry]:
    """Every entry, oldest first."""
    return [AuditEntry.from_row(r) for r in conn.execute("SELECT * FROM audit_log ORDER BY id")]
