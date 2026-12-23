"""Shared fixtures.

Adapted from Countersign's ``tests/conftest.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def fixtures() -> Path:
    """The committed synthetic fixtures (ADR-0008)."""
    return REPOSITORY / "fixtures"
