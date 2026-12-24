"""The query log is append-only, and its connection can do nothing else."""

from __future__ import annotations

import sqlite3

import pytest

from portfolio_agent.db.query_log import (
    CallStatus,
    ToolCall,
    append_query,
    list_queries,
    open_query_log,
)

CALLS = (
    ToolCall("get_study", {"study_id": "ST-001"}, CallStatus.ANSWERED, '{"as_of": "2026-12-01"}'),
    ToolCall("get_study", {"study_id": "ST-999"}, CallStatus.REFUSED, "Refused: unknown study"),
)


def _append(conn, question="What is ST-001?"):
    append_query(
        conn,
        session_id="s",
        asked_at="2026-12-23T09:00:00+00:00",
        question=question,
        model="m",
        tool_calls=CALLS,
        answer="A PK study.",
        ended="success",
        turns=2,
        cost_usd=0.001,
    )


@pytest.fixture
def log(loaded, tmp_path):
    conn = open_query_log(tmp_path / "portfolio.db")
    yield conn
    conn.close()


def test_an_entry_comes_back_as_it_was_written(log):
    """Covers: M6-REQ-04a, M6-REQ-04b"""
    _append(log)
    _append(log, "And ST-999?")
    first, second = list_queries(log)
    assert first.tool_calls == CALLS
    assert (first.question, first.answer, first.ended) == (
        "What is ST-001?",
        "A PK study.",
        "success",
    )
    assert (first.session_id, first.turns, first.cost_usd) == ("s", 2, 0.001)
    assert second.id > first.id


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE query_log SET answer = 'x'",
        "UPDATE query_log SET rowid = 99",
        "DELETE FROM query_log",
        *(
            f"{verb} INTO query_log"
            " (id, asked_at, question, model, tool_calls, answer, ended, turns)"
            " VALUES (1, 't', 'q', 'm', '[]', 'x', 'success', 0)"
            for verb in ("INSERT OR REPLACE", "REPLACE")
        ),
    ],
)
def test_an_entry_cannot_be_changed_removed_or_replaced(loaded, log, sql):
    """Through the store's ordinary connection, so only the triggers stand in the way.

    Covers: M6-REQ-04c, ADR-0004
    """
    _append(log)
    before = list_queries(log)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        loaded.execute(sql)
    assert list_queries(log) == before


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE studies SET status = 'complete'",
        "DELETE FROM milestones",
        "INSERT INTO cros VALUES ('CRO-99', 'New')",
        "INSERT INTO audit_log VALUES (99, 't', 'x', 'x', 'x', 1, '{}')",
        "SELECT * FROM studies",
        "UPDATE query_log SET answer = 'x'",
        "DELETE FROM query_log",
        "DROP TABLE query_log",
        "DROP TRIGGER query_log_no_update",
        "CREATE TABLE extra (x)",
        "CREATE TEMP TRIGGER t AFTER INSERT ON query_log BEGIN DELETE FROM studies; END",
        "ATTACH DATABASE ':memory:' AS other",
        "PRAGMA writable_schema = ON",
    ],
)
def test_the_log_connection_can_do_nothing_but_append(loaded, log, sql):
    """Covers: M6-REQ-04d, ADR-0001, ADR-0011"""
    _append(log)
    before = list(loaded.iterdump())
    with pytest.raises(sqlite3.DatabaseError, match=r"not authorized|prohibited"):
        log.execute(sql)
    assert list(loaded.iterdump()) == before


def test_a_log_that_cannot_be_written_is_refused_at_the_start(loaded, tmp_path):
    """Covers: M6-REQ-04e"""
    with pytest.raises(sqlite3.Error):
        open_query_log(tmp_path / "missing.db")
    assert not (tmp_path / "missing.db").exists()
    loaded.execute("DROP TABLE query_log")
    with pytest.raises(sqlite3.Error, match="query_log"):
        open_query_log(tmp_path / "portfolio.db")
