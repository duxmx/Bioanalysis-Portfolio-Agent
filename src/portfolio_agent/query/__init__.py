"""The read-only query layer: the only way an agent reaches the data."""

from collections.abc import Callable

from portfolio_agent.query.connection import open_read_only
from portfolio_agent.query.errors import (
    DateNotCoveredError,
    MismatchError,
    QueryError,
    StoreNotReadyError,
    UnknownValueError,
)
from portfolio_agent.query.forecasts import forecast_slip
from portfolio_agent.query.models import Result
from portfolio_agent.query.queries import (
    SQL_QUERIES,
    cro_scorecard,
    data_quality_report,
    get_study,
    list_studies,
    overdue_milestones,
    portfolio_summary,
    sample_status,
)

# Every question by name. The command reads this, and so will the MCP server.
QUERIES: dict[str, Callable[..., Result]] = {**SQL_QUERIES, "forecast_slip": forecast_slip}

__all__ = [
    "QUERIES",
    "DateNotCoveredError",
    "MismatchError",
    "QueryError",
    "StoreNotReadyError",
    "UnknownValueError",
    "cro_scorecard",
    "data_quality_report",
    "forecast_slip",
    "get_study",
    "list_studies",
    "open_read_only",
    "overdue_milestones",
    "portfolio_summary",
    "sample_status",
]
