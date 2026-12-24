"""Migrations and transactions (M2-REQ-01).

Adapted from Countersign's ``tests/test_db_schema.py``.
"""

from __future__ import annotations

import sqlite3

import pytest

from portfolio_agent.db import SchemaTooNewError, connect, connection, migrate, schema_version
from portfolio_agent.db.connection import transaction

TABLES = {
    "audit_log",
    "cro_aliases",
    "cros",
    "milestones",
    "quality_issues",
    "sample_counts",
    "snapshots",
    "source_records",
    "studies",
}
PROBE = (
    "INSERT INTO audit_log (occurred_at, actor, action, entity_type, entity_id)"
    " VALUES ('t', 'tester', 'probe', 'none', 0)"
)


def _names(conn, kind):
    return {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type=?", (kind,))}


def _count(conn):
    return conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]


def test_an_empty_database_gets_the_current_schema(db):
    """Covers: M2-REQ-01a"""
    assert _names(db, "table") >= TABLES
    assert _names(db, "trigger") == {
        "audit_log_no_update",
        "audit_log_no_delete",
        "audit_log_no_replace",
        "query_log_no_update",
        "query_log_no_delete",
        "query_log_no_replace",
    }
    assert db.execute("PRAGMA user_version").fetchone()[0] == schema_version()


def test_migrating_twice_changes_nothing(db):
    """Covers: M2-REQ-01a"""
    query = "SELECT type, name, sql FROM sqlite_master ORDER BY name"
    before = [tuple(r) for r in db.execute(query)]
    assert migrate(db) == schema_version()
    assert [tuple(r) for r in db.execute(query)] == before


def test_reopening_a_database_keeps_its_data(tmp_path):
    """Covers: M2-REQ-01a"""
    path = tmp_path / "portfolio.db"
    conn = connect(path)
    conn.execute(PROBE)
    conn.close()
    conn = connect(path)
    assert _count(conn) == 1
    conn.close()


def test_a_newer_schema_is_refused(tmp_path):
    """Covers: M2-REQ-01b"""
    path = tmp_path / "portfolio.db"
    raw = sqlite3.connect(path)
    raw.execute(f"PRAGMA user_version = {schema_version() + 1}")
    raw.close()
    with pytest.raises(SchemaTooNewError) as caught:
        connect(path)
    assert caught.value.found == schema_version() + 1


def test_a_failed_migration_leaves_the_previous_version(db, monkeypatch):
    """Covers: M2-REQ-01b"""
    good = connection._migrations()
    broken = (len(good) + 1, "CREATE TABLE half_done (id INTEGER);\nNOT VALID SQL;")
    monkeypatch.setattr(connection, "_migrations", lambda: [*good, broken])
    with pytest.raises(sqlite3.OperationalError):
        migrate(db)
    assert db.execute("PRAGMA user_version").fetchone()[0] == len(good)
    assert "half_done" not in _names(db, "table")
    assert not db.in_transaction


def test_foreign_keys_are_enforced(db):
    """Covers: M2-REQ-01c"""
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        db.execute("INSERT INTO cro_aliases (alias, cro_id) VALUES ('x', 'CRO-99')")


@pytest.mark.parametrize("bad", ["2026-13-01", "12/01/2026", "2026-12-01T00:00:00"])
def test_a_date_column_holds_only_iso_dates(db, bad):
    """M3 compares dates as text, which only works in one format.

    Covers: M2-REQ-01c
    """
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        db.execute(
            "INSERT INTO snapshots (kind, source, taken_at, as_of, record_count)"
            " VALUES ('portfolio', 's', 't', ?, 0)",
            (bad,),
        )


def test_a_nested_transaction_rolls_back_with_the_outer_one(db):
    """Covers: M2-REQ-06b"""
    with pytest.raises(RuntimeError), transaction(db):
        with transaction(db):
            db.execute(PROBE)
        raise RuntimeError("boom")
    assert _count(db) == 0
    assert not db.in_transaction
