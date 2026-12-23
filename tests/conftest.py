"""Shared fixtures.

Adapted from Countersign's ``tests/conftest.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from portfolio_agent.connectors.mock import MockPortfolioSource, MockSampleTracker
from portfolio_agent.db import connect
from portfolio_agent.generate import AS_OF
from portfolio_agent.standardize import load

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


@pytest.fixture
def loaded(db, fixtures: Path):
    """The store after one load of the committed fixtures."""
    load(
        db,
        MockPortfolioSource(fixtures),
        MockSampleTracker(fixtures),
        as_of=AS_OF.date(),
        actor="tester",
    )
    return db
