"""The query log: what was asked, what was called and what was answered.

Append-only, by the triggers in migration 0002 (ADR-0004). Written by the
assistant's process on a connection that can do nothing else (ADR-0011). The
model and its tools never hold that connection.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from portfolio_agent.db.connection import BUSY_TIMEOUT_MS


class CallStatus(StrEnum):
    ANSWERED = "answered"
    # Turned away with a reason: an unknown name, a wrong argument, no such tool.
    REFUSED = "refused"
    # Something broke while answering.
    FAILED = "failed"
    # The session ended first.
    NO_RESULT = "no_result"


@dataclass(frozen=True)
class ToolCall:
    tool: str
    arguments: dict[str, Any]
    status: CallStatus
    result: str


@dataclass(frozen=True)
class QueryEntry:
    id: int
    session_id: str | None
    asked_at: str
    question: str
    model: str
    tool_calls: tuple[ToolCall, ...]
    answer: str
    ended: str
    turns: int
    cost_usd: float | None


_READS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION}


def _only_append(
    action: int, first: str | None, second: str | None, _schema: str | None, _trigger: str | None
) -> int:
    """SQLite asks this about every step of every statement, triggers included."""
    allowed = (
        action in _READS
        or (action == sqlite3.SQLITE_INSERT and first == "query_log")
        or (action == sqlite3.SQLITE_READ and first == "query_log")
    )
    return sqlite3.SQLITE_OK if allowed else sqlite3.SQLITE_DENY


def open_query_log(path: Path | str) -> sqlite3.Connection:
    """A connection that can add to and read ``query_log``, and nothing else.

    Never creates or migrates a store. Raises sqlite3.Error if the log cannot
    be written, so that a question is not paid for and then lost.
    """
    conn = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=rw", uri=True)
    try:
        conn.isolation_level = None
        conn.row_factory = sqlite3.Row
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        conn.execute("SELECT id FROM query_log LIMIT 1")
        # Takes the write lock, so a file this process may not change fails here.
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("ROLLBACK")
        conn.set_authorizer(_only_append)
    except BaseException:
        conn.close()
        raise
    return conn


def append_query(
    conn: sqlite3.Connection,
    *,
    session_id: str | None,
    asked_at: str,
    question: str,
    model: str,
    tool_calls: tuple[ToolCall, ...],
    answer: str,
    ended: str,
    turns: int,
    cost_usd: float | None,
) -> None:
    """Record one question, however it ended."""
    conn.execute(
        "INSERT INTO query_log (session_id, asked_at, question, model, tool_calls, answer,"
        " ended, turns, cost_usd) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            session_id,
            asked_at,
            question,
            model,
            json.dumps([asdict(call) for call in tool_calls]),
            answer,
            ended,
            turns,
            cost_usd,
        ),
    )


def list_queries(conn: sqlite3.Connection) -> list[QueryEntry]:
    """Every entry, oldest first."""
    entries = []
    for row in conn.execute("SELECT * FROM query_log ORDER BY id"):
        calls = tuple(
            ToolCall(**{**call, "status": CallStatus(call["status"])})
            for call in json.loads(row["tool_calls"])
        )
        entries.append(QueryEntry(**{**dict(row), "tool_calls": calls}))
    return entries
