"""The two source systems this project reads (M1-REQ-01a).

Mock and any future live implementation satisfy these and run the same
contract tests (``tests/test_connector_contract.py``), so code written against
the mock behaves the same against the real thing, as far as the contract
reaches.

**Both are read-only, and that is structural rather than conventional.**
Neither protocol declares a method that changes anything, so there is nothing
for a caller to call and nothing for a live implementation to implement
(ADR-0001). A connector that grew a write method would not satisfy these
protocols; it would be a different interface.

Adapted from Countersign's ``src/countersign/connectors/base.py``, whose
protocols carry both reads and writes because that project acts on other
systems. This one only ever looks.
"""

from __future__ import annotations

from typing import Protocol

from portfolio_agent.connectors.models import PortfolioBatch, SampleBatch


class PortfolioSource(Protocol):
    """A project-management system holding studies and their milestones."""

    source: str

    def fetch_portfolio(self) -> PortfolioBatch:
        """Every project and task, with the records that could not be parsed.

        Returns them whole rather than paging: a real connector over a
        portfolio this size would page (``docs/workfront-shape.md`` records
        the documented result limit), and that is a connector concern which
        this contract deliberately does not expose.
        """
        ...


class SampleTracker(Protocol):
    """A bioanalytical sample-tracking system, keyed by its own study ref."""

    source: str

    def fetch_samples(self) -> SampleBatch:
        """Every sample record, with the records that could not be parsed."""
        ...
