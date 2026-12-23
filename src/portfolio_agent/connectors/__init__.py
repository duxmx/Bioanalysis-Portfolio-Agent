"""The source systems this project reads, and nothing it writes.

Each system has an interface (``base``) and an in-memory mock over committed
fixtures (``mock``). Both interfaces are read-only by construction: neither
declares a method that changes anything (ADR-0001).

Adapted from Countersign's ``src/countersign/connectors/__init__.py``.
"""

from portfolio_agent.connectors.base import PortfolioSource, SampleTracker
from portfolio_agent.connectors.errors import (
    ConnectorError,
    ConnectorRejected,
    ConnectorUnavailable,
    UnexpectedResponse,
)
from portfolio_agent.connectors.models import (
    PortfolioBatch,
    PortfolioProject,
    PortfolioTask,
    ProjectStatus,
    RejectedRecord,
    SampleBatch,
    SampleRecord,
    TaskStatus,
)

__all__ = [
    "ConnectorError",
    "ConnectorRejected",
    "ConnectorUnavailable",
    "PortfolioBatch",
    "PortfolioProject",
    "PortfolioSource",
    "PortfolioTask",
    "ProjectStatus",
    "RejectedRecord",
    "SampleBatch",
    "SampleRecord",
    "SampleTracker",
    "TaskStatus",
    "UnexpectedResponse",
]
