"""The package imports and reports one version."""

from __future__ import annotations

import re

import portfolio_agent

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def test_version_is_a_three_part_string():
    """__version__ is a plain three-part version.

    Covers: M0-REQ-01a
    """
    assert SEMVER.match(portfolio_agent.__version__), portfolio_agent.__version__


def test_the_package_docstring_states_the_data_is_synthetic():
    """A reader importing the package is told the data is not real.

    The claim appears in the README, the CLI epilog and here, because each is
    a place someone meets the project first.

    Covers: ADR-0008
    """
    assert portfolio_agent.__doc__ is not None
    assert "synthetic" in portfolio_agent.__doc__
