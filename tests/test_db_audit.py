"""The audit log is append-only, whoever writes the SQL (ADR-0004).

Adapted from Countersign's ``tests/test_db_audit.py``.
"""

from __future__ import annotations

import sqlite3

import pytest

from portfolio_agent.db import append_audit, list_audit


def _entry(db, actor="tester"):
    return append_audit(
        db, actor=actor, action="standardize", entity_type="snapshot", entity_id=1, detail={"n": 1}
    )


def test_entries_are_listed_oldest_first(db):
    """Covers: M2-REQ-06b"""
    first, second = _entry(db), _entry(db)
    assert list_audit(db) == [first, second]
    assert first.detail == {"n": 1}


@pytest.mark.parametrize(
    "sql", ["UPDATE audit_log SET actor = 'someone else'", "DELETE FROM audit_log"]
)
def test_an_entry_cannot_be_changed_or_removed(db, sql):
    """Even raw SQL cannot rewrite history.

    Covers: M2-REQ-06c, ADR-0004
    """
    entry = _entry(db)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        db.execute(sql)
    assert list_audit(db) == [entry]


@pytest.mark.parametrize("verb", ["INSERT OR REPLACE", "REPLACE"])
def test_an_entry_cannot_be_replaced(db, verb):
    """SQLite skips delete triggers when a REPLACE removes the old row.

    Covers: M2-REQ-06c, ADR-0004
    """
    entry = _entry(db)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        db.execute(
            f"{verb} INTO audit_log (id, occurred_at, actor, action, entity_type, entity_id)"
            " VALUES (?, 't', 'someone else', 'standardize', 'snapshot', 1)",
            (entry.id,),
        )
    assert list_audit(db) == [entry]
    assert _entry(db).id > entry.id


def test_every_entry_names_who_acted(db):
    """Covers: M2-REQ-06b"""
    with pytest.raises(sqlite3.IntegrityError):
        _entry(db, actor="")
