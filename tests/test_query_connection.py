"""The query layer's connection cannot write (ADR-0001)."""

from __future__ import annotations

import sqlite3

import pytest

from portfolio_agent.db import connect, schema_version
from portfolio_agent.query import QUERIES, StoreNotReadyError, list_studies, open_read_only
from portfolio_agent.query.connection import one_state

ARGUMENTS = {
    "get_study": {"study_id": "ST-001"},
    "cro_scorecard": {"cro": "CRO-01"},
    "portfolio_summary": {"group_by": "cro"},
}


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO cros VALUES ('CRO-99', 'x')",
        "INSERT OR REPLACE INTO cros VALUES ('CRO-01', 'x')",
        "UPDATE studies SET status = 'complete'",
        "DELETE FROM milestones",
        "DROP TABLE studies",
        "CREATE TABLE extra (x)",
        "PRAGMA user_version = 99",
        "PRAGMA journal_mode = WAL",
    ],
)
def test_a_write_through_the_query_connection_fails(store, sql):
    """Covers: M3-REQ-01a, ADR-0001"""
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        store.execute(sql)


@pytest.mark.parametrize("name", ["portfolio.db", "new.db"])
def test_no_other_file_can_be_opened_for_writing(store, tmp_path, name):
    """mode=ro covers one file. ATTACH would open a second handle that can
    write, even to the same store.

    Covers: M3-REQ-01a, ADR-0001
    """
    target = tmp_path / name
    existed = target.exists()
    for sql in (f"ATTACH '{target.as_posix()}' AS other", f"VACUUM INTO '{tmp_path}/copy.db'"):
        with pytest.raises(sqlite3.OperationalError):
            store.execute(sql)
    assert target.exists() == existed
    assert not (tmp_path / "copy.db").exists()


def test_a_missing_store_is_refused_and_not_created(tmp_path):
    """Covers: M3-REQ-01b"""
    path = tmp_path / "absent" / "portfolio.db"
    with pytest.raises(StoreNotReadyError, match="bpa standardize"):
        open_read_only(path)
    assert not path.parent.exists()


def test_an_empty_store_says_to_load_it(db, tmp_path):
    """Covers: M3-REQ-01b"""
    conn = open_read_only(tmp_path / "portfolio.db")
    with pytest.raises(StoreNotReadyError, match="holds no data"):
        list_studies(conn)
    assert not conn.in_transaction
    conn.close()


@pytest.mark.parametrize(("change", "message"), [(-1, "older"), (1, "newer")])
def test_another_schema_version_is_refused_and_not_migrated(tmp_path, change, message):
    """Covers: M3-REQ-01b"""
    path = tmp_path / "portfolio.db"
    connect(path).close()
    raw = sqlite3.connect(path)
    raw.execute(f"PRAGMA user_version = {schema_version() + change}")
    with pytest.raises(StoreNotReadyError, match=message):
        open_read_only(path)
    assert raw.execute("PRAGMA user_version").fetchone()[0] == schema_version() + change
    raw.close()


def test_a_file_that_is_not_a_store_is_refused(tmp_path):
    """Covers: M3-REQ-01b"""
    path = tmp_path / "notes.db"
    path.write_text("not a database, but long enough to be read as a header" * 40)
    with pytest.raises(StoreNotReadyError, match="not a readable store"):
        open_read_only(path)


def test_a_path_with_uri_characters_stays_read_only(tmp_path):
    """Covers: M3-REQ-01a"""
    path = tmp_path / "50% #1.db"
    connect(path).close()
    conn = open_read_only(path)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        conn.execute("DELETE FROM cros")
    conn.close()


@pytest.mark.parametrize("name", QUERIES)
def test_every_answer_is_read_in_one_transaction(store, name):
    """Covers: M3-REQ-05d"""
    statements: list[str] = []
    store.set_trace_callback(statements.append)
    QUERIES[name](store, **ARGUMENTS.get(name, {}))
    store.set_trace_callback(None)
    assert statements[0] == "BEGIN"
    assert statements[-1] == "ROLLBACK"
    assert statements.count("BEGIN") == 1


def test_a_load_cannot_change_an_answer_midway(store, loaded):
    """Covers: M3-REQ-05d"""
    loaded.execute("PRAGMA busy_timeout = 0")
    with one_state(store):
        before = store.execute("SELECT count(*) FROM cros").fetchone()[0]
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            loaded.execute("INSERT INTO cros VALUES ('CRO-99', 'x')")
        assert store.execute("SELECT count(*) FROM cros").fetchone()[0] == before
    loaded.execute("INSERT INTO cros VALUES ('CRO-99', 'x')")
