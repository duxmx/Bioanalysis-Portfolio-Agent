"""Shared fixtures.

Adapted from Countersign's ``tests/conftest.py``.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from portfolio_agent.connectors.mock import MockPortfolioSource, MockSampleTracker
from portfolio_agent.db import connect
from portfolio_agent.generate import AS_OF
from portfolio_agent.query import open_read_only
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


@pytest.fixture(scope="session")
def _loaded_once(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One load of the committed fixtures, copied by each test that needs it."""
    path = tmp_path_factory.mktemp("store") / "portfolio.db"
    folder = REPOSITORY / "fixtures"
    conn = connect(path)
    load(
        conn,
        MockPortfolioSource(folder),
        MockSampleTracker(folder),
        as_of=AS_OF.date(),
        actor="tester",
    )
    conn.close()
    return path


@pytest.fixture
def loaded(_loaded_once: Path, tmp_path: Path):
    """The store after one load, private to this test and writable."""
    path = tmp_path / "portfolio.db"
    shutil.copyfile(_loaded_once, path)
    conn = connect(path)
    yield conn
    conn.close()


@pytest.fixture
def store(loaded, tmp_path: Path):
    """The loaded store, through the connection an agent is given."""
    conn = open_read_only(tmp_path / "portfolio.db")
    yield conn
    conn.close()
