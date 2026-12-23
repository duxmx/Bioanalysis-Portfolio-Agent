"""The store: SQLite with migrations and an append-only audit log.

Adapted from Countersign's ``src/countersign/db/__init__.py``.
"""

from portfolio_agent.db.audit import AuditEntry, append_audit, list_audit
from portfolio_agent.db.connection import connect, migrate, schema_version, transaction
from portfolio_agent.db.errors import DataError, SchemaTooNewError

__all__ = [
    "AuditEntry",
    "DataError",
    "SchemaTooNewError",
    "append_audit",
    "connect",
    "list_audit",
    "migrate",
    "schema_version",
    "transaction",
]
