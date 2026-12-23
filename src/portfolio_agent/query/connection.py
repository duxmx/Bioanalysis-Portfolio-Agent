"""The connection everything an agent can reach is given (ADR-0001).

Read-only is a property of the handle, not of the functions that use it, so a
mistake in a query cannot become a write.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from portfolio_agent.db.connection import BUSY_TIMEOUT_MS, schema_version
from portfolio_agent.query.errors import StoreNotReadyError


def open_read_only(path: Path | str) -> sqlite3.Connection:
    """Open the store at ``path`` so that nothing can be written through it.

    Never creates or migrates: loading data is something a person runs.
    """
    path = Path(path).resolve()
    if not path.is_file():
        raise StoreNotReadyError(f"no store at {path}; run `bpa standardize` first")
    # as_uri() escapes characters such as ? and %, which would otherwise be
    # read as part of the URI and could drop mode=ro.
    conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, isolation_level=None)
    # mode=ro covers this file only. An ATTACH, even of the same file, opens a
    # handle that can write. SQL cannot raise this limit again.
    conn.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        _check_schema(conn, path)
    except BaseException:
        conn.close()
        raise
    return conn


def _check_schema(conn: sqlite3.Connection, path: Path) -> None:
    try:
        found = conn.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.DatabaseError as exc:
        raise StoreNotReadyError(f"{path} is not a readable store: {exc}") from exc
    supported = schema_version()
    if found < supported:
        raise StoreNotReadyError(
            f"{path} has schema version {found}, older than {supported}; run `bpa standardize`"
        )
    if found > supported:
        raise StoreNotReadyError(
            f"{path} has schema version {found}, newer than the supported {supported};"
            " update this package"
        )


@contextmanager
def one_state(conn: sqlite3.Connection) -> Iterator[None]:
    """Answer from one state of the store, even if a load commits midway.

    A transaction that only reads. Joins one already open, so a function may
    call another.
    """
    if conn.in_transaction:
        yield
        return
    conn.execute("BEGIN")
    try:
        yield
    finally:
        conn.execute("ROLLBACK")
