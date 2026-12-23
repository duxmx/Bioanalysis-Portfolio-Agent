"""Shared fixtures.

Adapted from Countersign's ``tests/conftest.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from portfolio_agent.db import connect

REPOSITORY = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def fixtures() -> Path:
    """The committed synthetic fixtures (ADR-0008)."""
    return REPOSITORY / "fixtures"


@pytest.fixture
def db(tmp_path: Path):
    """A fresh, migrated database file per test, never in ``data/``."""
    conn = connect(tmp_path / "portfolio.db")
    yield conn
    conn.close()
